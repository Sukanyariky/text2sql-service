"""Runs approved SQL against the database and returns the rows."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import SQLAlchemyError

_MAX_SAMPLE_VALUES = 10   # only list values for columns with this many or fewer


class DatabaseError(Exception):
    """Raised when the database cannot be read. The message is safe to show users."""


@dataclass
class QueryResult:
    """What a query returns: column names, rows, and whether rows were cut off."""

    columns: list[str]
    rows: list[list[Any]]
    truncated: bool


def _is_text(column_type: Any) -> bool:
    """True for text-like column types (TEXT, VARCHAR, CHAR)."""
    return any(word in str(column_type).upper() for word in ("TEXT", "CHAR"))


class DatabaseClient:
    """Reads the schema and runs queries through SQLAlchemy."""

    def __init__(self, database_url: str, max_rows: int = 200) -> None:
        engine_options: dict[str, Any] = {"pool_pre_ping": True}
        if database_url.startswith("postgresql"):
            engine_options.update(pool_size=5, max_overflow=5)
        self._engine = create_engine(database_url, **engine_options)
        self._max_rows = max_rows
        self._schema_cache: str | None = None

    def table_names(self) -> set[str]:
        """Names of all tables, used as the validator's allowlist."""
        try:
            return set(inspect(self._engine).get_table_names())
        except SQLAlchemyError as exc:
            raise DatabaseError("Could not read the database tables.") from exc

    def get_schema(self) -> str:
        """Schema description for the prompt; built once, then reused."""
        if self._schema_cache is None:
            self._schema_cache = self._build_schema()
        return self._schema_cache

    def _build_schema(self) -> str:
        """Tables, columns, keys, relationships, and allowed values of short text columns."""
        try:
            inspector = inspect(self._engine)
            lines = []
            with self._engine.connect() as connection:
                for table in sorted(inspector.get_table_names()):
                    primary_keys = set(
                        inspector.get_pk_constraint(table).get("constrained_columns") or []
                    )
                    lines.append(f"Table {table}:")
                    for column in inspector.get_columns(table):
                        name, column_type = column["name"], column["type"]
                        marker = " PRIMARY KEY" if name in primary_keys else ""
                        hint = ""
                        if _is_text(column_type):
                            values = self._sample_values(connection, table, name)
                            if values:
                                hint = " values: " + ", ".join(f"'{v}'" for v in values)
                        lines.append(f"  {name} ({column_type}){marker}{hint}")
                    for fk in inspector.get_foreign_keys(table):
                        for local, remote in zip(fk["constrained_columns"], fk["referred_columns"]):
                            lines.append(f"  {local} -> {fk['referred_table']}.{remote}")
        except SQLAlchemyError as exc:
            raise DatabaseError("Could not read the database schema.") from exc
        return "\n".join(lines)

    @staticmethod
    def _sample_values(connection: Any, table: str, column: str) -> list[str]:
        """Distinct values of a text column, but only if there are few of them."""
        rows = connection.execute(
            text(
                f'SELECT DISTINCT "{column}" FROM "{table}" '
                f'WHERE "{column}" IS NOT NULL LIMIT {_MAX_SAMPLE_VALUES + 1}'
            )
        ).fetchall()
        if len(rows) > _MAX_SAMPLE_VALUES:
            return []   # too many values (e.g. product names): don't list them
        return sorted(str(row[0]) for row in rows)

    def run_query(self, sql: str) -> QueryResult:
        """Run one approved query and return at most max_rows rows."""
        try:
            with self._engine.connect() as connection:
                result = connection.execute(text(sql))
                columns = list(result.keys())
                fetched = result.fetchmany(self._max_rows + 1)
        except SQLAlchemyError as exc:
            raise DatabaseError("The query could not be run on the database.") from exc

        truncated = len(fetched) > self._max_rows
        rows = [
            [float(value) if isinstance(value, Decimal) else value for value in row]
            for row in fetched[: self._max_rows]
        ]
        return QueryResult(columns=columns, rows=rows, truncated=truncated)