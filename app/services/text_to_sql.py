"""The 'head chef': runs the full question -> SQL -> answer flow."""

from dataclasses import dataclass

from app.db.client import DatabaseClient, QueryResult
from app.sql.generator import SQLGenerator
from app.sql.validator import SQLValidator


@dataclass
class TextToSQLAnswer:
    """Everything we return for one question."""

    question: str
    sql: str
    result: QueryResult


class TextToSQLService:
    """Coordinates the specialists; does none of their work itself."""

    def __init__(
        self,
        generator: SQLGenerator,
        validator: SQLValidator,
        database: DatabaseClient,
    ) -> None:
        self._generator = generator    # composition: the service HAS these parts
        self._validator = validator
        self._database = database

    def ask(self, question: str) -> TextToSQLAnswer:
        schema = self._database.get_schema()               # 1. which tables exist?
        sql = self._generator.generate(question, schema)   # 2. question -> SQL (LLM)
        safe_sql = self._validator.validate(sql)           # 3. inspector checks it
        result = self._database.run_query(safe_sql)        # 4. run it (read-only)
        return TextToSQLAnswer(question=question, sql=safe_sql, result=result)