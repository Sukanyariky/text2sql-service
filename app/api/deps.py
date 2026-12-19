"""Provides shared objects and checks to the endpoints (FastAPI dependency injection)."""

import secrets
from functools import lru_cache

from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader

from app.core.config import Settings, get_settings
from app.services.factory import build_text_to_sql_service
from app.services.text_to_sql import TextToSQLService

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


@lru_cache
def get_service() -> TextToSQLService:
    """Build the service once and reuse it for every request."""
    return build_text_to_sql_service(get_settings())


def require_api_key(
    api_key: str | None = Security(api_key_header),
    settings: Settings = Depends(get_settings),
) -> None:
    """Allow the request only if it carries the correct X-API-Key header."""
    if not settings.api_key:
        return  # no key configured: protection is off (local development only)
    if api_key is None or not secrets.compare_digest(api_key, settings.api_key):
        raise HTTPException(status_code=401, detail="Missing or invalid API key.")
