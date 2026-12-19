"""Builds a ready-to-use TextToSQLService from settings (the 'wiring')."""

from app.core.config import Settings
from app.db.client import DatabaseClient
from app.llm.ollama_client import OllamaClient
from app.services.text_to_sql import TextToSQLService
from app.sql.generator import SQLGenerator
from app.sql.validator import SQLValidator


def build_text_to_sql_service(settings: Settings) -> TextToSQLService:
    """Create every part from settings and plug them together."""
    llm = OllamaClient(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        timeout_seconds=settings.llm_timeout_seconds,
        max_attempts=settings.llm_max_attempts,
        backoff_seconds=settings.llm_retry_backoff_seconds,
    )
    database = DatabaseClient(settings.database_url, max_rows=settings.max_rows)

    return TextToSQLService(
        generator=SQLGenerator(llm, dialect=settings.sql_dialect),
        validator=SQLValidator(
            allowed_tables=database.table_names(),  # allowlist = real tables
            dialect=settings.sql_dialect,
        ),
        database=database,
        model_name=settings.ollama_model,
    )
