"""Tests the full pipeline with a fake LLM and a temporary database."""

import asyncio
import sqlite3

import pytest

from app.db.client import DatabaseClient
from app.llm.base import LLMClient
from app.services.text_to_sql import TextToSQLService
from app.sql.generator import SQLGenerator
from app.sql.validator import SQLValidator, UnsafeSQLError


class FakeLLM(LLMClient):
    """Returns whatever SQL we tell it to, so no Ollama is needed."""

    def __init__(self, reply: str) -> None:
        self.reply = reply

    async def generate(self, prompt: str) -> str:
        return self.reply


def make_service(tmp_path, llm_reply: str) -> TextToSQLService:
    """Build a service with a fake LLM and a fresh throwaway database."""
    db_file = tmp_path / "test.db"
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE sales (product TEXT, sales REAL, region TEXT)")
        conn.executemany(
            "INSERT INTO sales VALUES (?, ?, ?)",
            [("Laptop", 1000, "East"), ("Phone", 500, "West")],
        )
    return TextToSQLService(
        generator=SQLGenerator(FakeLLM(llm_reply)),
        validator=SQLValidator(allowed_tables={"sales"}),
        database=DatabaseClient(f"sqlite:///{db_file.as_posix()}"),
    )


def test_question_returns_rows(tmp_path):
    service = make_service(
        tmp_path,
        "SELECT region, SUM(sales) AS total FROM sales GROUP BY region ORDER BY region",
    )
    answer = asyncio.run(service.ask("Total sales by region?"))
    assert answer.result.columns == ["region", "total"]
    assert answer.result.rows == [["East", 1000.0], ["West", 500.0]]


def test_unsafe_sql_from_model_is_blocked(tmp_path):
    service = make_service(tmp_path, "DROP TABLE sales")
    with pytest.raises(UnsafeSQLError):
        asyncio.run(service.ask("Delete everything"))
