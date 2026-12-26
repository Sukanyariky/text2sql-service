"""Builds a ready-to-use TextToSQLService from settings (the 'wiring')."""

from app.core.config import Settings
from app.db.client import DatabaseClient
from app.llm.base import LLMClient
from app.llm.ollama_client import OllamaClient
from app.llm.openai_compatible_client import OpenAICompatibleClient
from app.services.text_to_sql import TextToSQLService
from app.sql.generator import SQLGenerator
from app.sql.validator import SQLValidator


def build_llm_client(settings: Settings) -> LLMClient:
    """Pick the model provider from settings: local Ollama or a hosted OpenAI-compatible API."""
    if settings.llm_provider == "openai_compatible":
        return OpenAICompatibleClient(
            base_url=settings.llm_api_base_url,
            api_key=settings.llm_api_key,
            model=settings.llm_api_model,
            timeout_seconds=settings.llm_timeout_seconds,
            max_attempts=settings.llm_max_attempts,
            backoff_seconds=settings.llm_retry_backoff_seconds,
        )
    if settings.llm_provider == "ollama":
        return OllamaClient(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            timeout_seconds=settings.llm_timeout_seconds,
            max_attempts=settings.llm_max_attempts,
            backoff_seconds=settings.llm_retry_backoff_seconds,
        )
    raise ValueError(
        f"Unknown LLM_PROVIDER {settings.llm_provider!r}; use 'ollama' or 'openai_compatible'."
    )


def build_text_to_sql_service(settings: Settings) -> TextToSQLService:
    """Create every part from settings and plug them together."""
    llm = build_llm_client(settings)
    database = DatabaseClient(settings.database_url, max_rows=settings.max_rows)

    return TextToSQLService(
        generator=SQLGenerator(llm, dialect=settings.sql_dialect),
        validator=SQLValidator(
            allowed_tables=database.table_names(),
            dialect=settings.sql_dialect,
        ),
        database=database,
        model_name=getattr(llm, "model_name", "unknown"),
    )
