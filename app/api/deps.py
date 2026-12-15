"""Provides shared objects to the endpoints (FastAPI dependency injection)."""

from functools import lru_cache

from app.core.config import get_settings
from app.services.factory import build_text_to_sql_service
from app.services.text_to_sql import TextToSQLService


@lru_cache
def get_service() -> TextToSQLService:
    """Build the service once and reuse it for every request."""
    return build_text_to_sql_service(get_settings())