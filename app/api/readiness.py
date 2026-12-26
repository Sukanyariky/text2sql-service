"""Readiness checks: can the service actually answer questions right now?"""

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings


def database_ready(database_url: str) -> bool:
    """True if we can open a connection and run a trivial query."""
    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        return False
    finally:
        engine.dispose()


def llm_ready(settings: Settings) -> bool:
    """True if the configured model provider is usable."""
    if settings.llm_provider == "openai_compatible":
        # Free tiers are rate-limited, so we don't spend a real request on every
        # readiness check; we only confirm a key is configured.
        return bool(settings.llm_api_key)
    return _ollama_ready(settings.ollama_base_url)


def _ollama_ready(base_url: str) -> bool:
    try:
        return httpx.get(f"{base_url.rstrip('/')}/api/tags", timeout=3).status_code == 200
    except httpx.HTTPError:
        return False
