"""Checks generated SQL before it is allowed anywhere near the database."""

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

# Operations that change data or structure. Looked up by name because a few
# names differ between sqlglot versions; any that don't exist are skipped.
_FORBIDDEN_NAMES = (
    "Insert", "Update", "Delete", "Merge", "Drop", "Create",
    "Alter", "AlterTable", "TruncateTable", "Command",
)
_FORBIDDEN = tuple(getattr(exp, n) for n in _FORBIDDEN_NAMES if hasattr(exp, n))


class UnsafeSQLError(Exception):
    """Raised when SQL is invalid or not allowed to run."""


class SQLValidator:
    """Approves only single, read-only SELECT queries on allowed tables."""

    def __init__(self, allowed_tables: set[str], dialect: str = "sqlite") -> None:
        self._allowed_tables = {t.lower() for t in allowed_tables}
        self._dialect = dialect

    def validate(self, sql: str) -> str:
        """Return the SQL unchanged if it is safe; otherwise raise UnsafeSQLError."""
        # Check 1: can it be read as SQL at all?
        try:
            statements = [s for s in sqlglot.parse(sql, read=self._dialect) if s]
        except ParseError as exc:
            raise UnsafeSQLError("The generated SQL could not be parsed.") from exc

        # Check 2: exactly one statement (blocks "SELECT ...; DROP TABLE ...").
        if len(statements) != 1:
            raise UnsafeSQLError("Exactly one SQL statement is allowed.")
        tree = statements[0]

        # Check 3: the statement itself must be a SELECT.
        if not isinstance(tree, exp.Select):
            raise UnsafeSQLError("Only SELECT queries are allowed.")

        # Check 4: nothing data-changing hidden anywhere inside it.
        if any(True for _ in tree.find_all(*_FORBIDDEN)):
            raise UnsafeSQLError("The query contains a data-changing operation.")

        # Check 5: only approved tables (temporary WITH-tables don't count).
        cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
        used_tables = {t.name.lower() for t in tree.find_all(exp.Table)} - cte_names
        unknown = used_tables - self._allowed_tables
        if unknown:
            raise UnsafeSQLError(
                f"Query uses tables that are not allowed: {', '.join(sorted(unknown))}."
            )

        return sql