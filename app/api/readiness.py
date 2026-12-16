"""Readiness checks: can the service actually answer questions right now?"""

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError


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
        engine.dispose()   # close the test connection


def llm_ready(ollama_base_url: str) -> bool:
    """True if the Ollama server answers within 3 seconds."""
    try:
        response = httpx.get(f"{ollama_base_url.rstrip('/')}/api/tags", timeout=3)
        return response.status_code == 200
    except httpx.HTTPError:
        return False