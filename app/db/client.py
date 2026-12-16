"""Runs approved SQL against the database and returns the rows."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import SQLAlchemyError


class DatabaseError(Exception):
    """Raised when the database cannot be read. The message is safe to show users."""


@dataclass
class QueryResult:
    """What a query returns: column names, rows, and whether rows were cut off."""

    columns: list[str]
    rows: list[list[Any]]
    truncated: bool


class DatabaseClient:
    """Reads the schema and runs queries through SQLAlchemy."""

    def __init__(self, database_url: str, max_rows: int = 200) -> None:
        engine_options: dict[str, Any] = {"pool_pre_ping": True}   # check a connection works before using it
        if database_url.startswith("postgresql"):
            engine_options.update(pool_size=5, max_overflow=5)     # at most 5 kept + 5 extra connections
        self._engine = create_engine(database_url, **engine_options)
        self._max_rows = max_rows

    def table_names(self) -> set[str]:
        """Names of all tables, used as the validator's allowlist."""
        try:
            return set(inspect(self._engine).get_table_names())
        except SQLAlchemyError as exc:
            raise DatabaseError("Could not read the database tables.") from exc

    def get_schema(self) -> str:
        """Describe tables, columns, primary keys and relationships for the prompt."""
        try:
            inspector = inspect(self._engine)
            lines = []
            for table in sorted(inspector.get_table_names()):
                primary_keys = set(
                    inspector.get_pk_constraint(table).get("constrained_columns") or []
                )
                lines.append(f"Table {table}:")
                for column in inspector.get_columns(table):
                    marker = " PRIMARY KEY" if column["name"] in primary_keys else ""
                    lines.append(f"  {column['name']} ({column['type']}){marker}")
                for fk in inspector.get_foreign_keys(table):
                    for local, remote in zip(fk["constrained_columns"], fk["referred_columns"]):
                        lines.append(f"  {local} -> {fk['referred_table']}.{remote}")
        except SQLAlchemyError as exc:
            raise DatabaseError("Could not read the database schema.") from exc
        return "\n".join(lines)

    def run_query(self, sql: str) -> QueryResult:
        """Run one approved query and return at most max_rows rows."""
        try:
            with self._engine.connect() as connection:
                result = connection.execute(text(sql))
                columns = list(result.keys())
                fetched = result.fetchmany(self._max_rows + 1)   # 1 extra to detect "more"
        except SQLAlchemyError as exc:
            raise DatabaseError("The query could not be run on the database.") from exc

        truncated = len(fetched) > self._max_rows
        rows = [
            [float(value) if isinstance(value, Decimal) else value for value in row]
            for row in fetched[: self._max_rows]
        ]
        return QueryResult(columns=columns, rows=rows, truncated=truncated)