"""Logging tests: request IDs, JSON shape, and no sensitive text in logs."""

import asyncio
import json
import logging
import sqlite3

from fastapi.testclient import TestClient

from app.core.logging import JsonFormatter
from app.db.client import DatabaseClient
from app.llm.base import LLMClient
from app.main import app
from app.services.text_to_sql import TextToSQLService
from app.sql.generator import SQLGenerator
from app.sql.validator import SQLValidator


def test_response_carries_a_generated_request_id():
    response = TestClient(app).get("/health")
    assert len(response.headers["X-Request-ID"]) == 12


def test_incoming_request_id_is_reused():
    response = TestClient(app).get("/health", headers={"X-Request-ID": "abc123"})
    assert response.headers["X-Request-ID"] == "abc123"


def test_formatter_outputs_json_with_extra_fields():
    record = logging.LogRecord("app.test", logging.INFO, __file__, 1, "hello", None, None)
    record.duration_ms = 12.5
    entry = json.loads(JsonFormatter().format(record))
    assert entry["message"] == "hello"
    assert entry["level"] == "INFO"
    assert entry["duration_ms"] == 12.5


class FakeLLM(LLMClient):
    async def generate(self, prompt: str) -> str:
        return "SELECT region FROM sales"


def test_service_logs_timings_but_not_the_question(tmp_path, caplog):
    db_file = tmp_path / "test.db"
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE sales (region TEXT)")
        conn.execute("INSERT INTO sales VALUES ('East')")
    service = TextToSQLService(
        generator=SQLGenerator(FakeLLM()),
        validator=SQLValidator(allowed_tables={"sales"}),
        database=DatabaseClient(f"sqlite:///{db_file.as_posix()}"),
        model_name="fake-model",
    )
    secret_question = "What is the confidential revenue of project Falcon?"

    with caplog.at_level(logging.INFO):
        asyncio.run(service.ask(secret_question))

    record = next(r for r in caplog.records if r.getMessage() == "text_to_sql completed")
    assert record.sql_validation == "passed"
    assert record.execution == "succeeded"
    assert record.model == "fake-model"
    assert "llm_ms" in record.__dict__
    everything_logged = " ".join(str(r.__dict__) for r in caplog.records)
    assert secret_question not in everything_logged
