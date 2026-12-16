"""The 'head chef': runs the full question -> SQL -> answer flow."""

import asyncio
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
        self._generator = generator
        self._validator = validator
        self._database = database

    async def ask(self, question: str) -> TextToSQLAnswer:
        # The database client is synchronous, so it runs in a worker thread
        # (asyncio.to_thread) to avoid blocking other requests while it works.
        schema = await asyncio.to_thread(self._database.get_schema)
        sql = await self._generator.generate(question, schema)          # async LLM call
        safe_sql = self._validator.validate(sql)                        # fast CPU work
        result = await asyncio.to_thread(self._database.run_query, safe_sql)
        return TextToSQLAnswer(question=question, sql=safe_sql, result=result)