"""Checks generated SQL before it is allowed anywhere near the database."""

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

# Operations that change data or structure. Looked up by name because a few
# names differ between sqlglot versions; any that don't exist are skipped.
_FORBIDDEN_NAMES = (
    "Insert",
    "Update",
    "Delete",
    "Merge",
    "Drop",
    "Create",
    "Alter",
    "AlterTable",
    "TruncateTable",
    "Command",
    "Into",
)
_FORBIDDEN = tuple(getattr(exp, n) for n in _FORBIDDEN_NAMES if hasattr(exp, n))

# Functions a data question never needs: server control, file access, remote links.
_BLOCKED_FUNCTION_PREFIXES = ("pg_",)
_BLOCKED_FUNCTIONS = {
    "dblink",
    "dblink_exec",
    "lo_import",
    "lo_export",
    "set_config",
    "current_setting",
    "query_to_xml",
    "table_to_xml",
}
_ALLOWED_SCHEMAS = {"", "public"}


class UnsafeSQLError(Exception):
    """Raised when SQL is invalid or not allowed to run."""


def _function_name(func: exp.Func) -> str:
    """The lower-case name of a function call in the SQL tree."""
    if isinstance(func, exp.Anonymous):  # functions sqlglot doesn't know by name
        return func.name.lower()
    return func.sql_name().lower()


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

        # Check 4: nothing data-changing hidden inside (incl. SELECT ... INTO).
        if any(True for _ in tree.find_all(*_FORBIDDEN)):
            raise UnsafeSQLError("The query contains a data-changing operation.")

        # Check 5: no dangerous functions.
        for func in tree.find_all(exp.Func):
            name = _function_name(func)
            if name in _BLOCKED_FUNCTIONS or name.startswith(_BLOCKED_FUNCTION_PREFIXES):
                raise UnsafeSQLError(f"The function '{name}' is not allowed.")

        # Check 6: only approved tables, only in the public schema.
        cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
        used_tables = set()
        for table in tree.find_all(exp.Table):
            if table.db.lower() not in _ALLOWED_SCHEMAS:
                raise UnsafeSQLError(f"Schema '{table.db}' is not allowed.")
            used_tables.add(table.name.lower())
        unknown = used_tables - cte_names - self._allowed_tables
        if unknown:
            raise UnsafeSQLError(
                f"Query uses tables that are not allowed: {', '.join(sorted(unknown))}."
            )

        return sql
