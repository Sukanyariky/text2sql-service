"""The 'head chef': runs the full question -> SQL -> answer flow."""

import asyncio
import logging
import time
from dataclasses import dataclass

from app.db.client import DatabaseClient, QueryResult
from app.sql.generator import SQLGenerator
from app.sql.validator import SQLValidator

logger = logging.getLogger("app.text_to_sql")


def _ms_since(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 1)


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
        model_name: str = "unknown",
    ) -> None:
        self._generator = generator
        self._validator = validator
        self._database = database
        self._model_name = model_name

    async def ask(self, question: str) -> TextToSQLAnswer:
        # Logged: timings, statuses and sizes. Never the question text, the SQL or result rows.
        details = {
            "operation": "text_to_sql",
            "model": self._model_name,
            "question_chars": len(question),
            "sql_validation": "not_run",
            "execution": "not_run",
        }
        start = time.perf_counter()
        try:
            schema = await asyncio.to_thread(self._database.get_schema)

            step = time.perf_counter()
            sql = await self._generator.generate(question, schema)
            details["llm_ms"] = _ms_since(step)

            details["sql_validation"] = "rejected"      # assume the worst until it passes
            safe_sql = self._validator.validate(sql)
            details["sql_validation"] = "passed"

            step = time.perf_counter()
            details["execution"] = "failed"              # assume the worst until it succeeds
            result = await asyncio.to_thread(self._database.run_query, safe_sql)
            details["db_ms"] = _ms_since(step)
            details["execution"] = "succeeded"
            details["row_count"] = len(result.rows)
        except Exception as exc:
            details["error_category"] = type(exc).__name__
            details["total_ms"] = _ms_since(start)
            logger.warning("text_to_sql failed", extra=details)
            raise
        details["total_ms"] = _ms_since(start)
        logger.info("text_to_sql completed", extra=details)
        return TextToSQLAnswer(question=question, sql=safe_sql, result=result)