"""Creates the FastAPI application."""

from fastapi import FastAPI

from app.api.errors import register_error_handlers
from app.api.middleware import request_logging_middleware
from app.api.routes import router
from app.core.config import get_settings
from app.core.logging import configure_logging

configure_logging(get_settings().log_level)

app = FastAPI(
    title="Text-to-SQL Service",
    version="0.6.0",
    description="Ask questions about your data in plain English; get safe, validated SQL and results.",
)
app.middleware("http")(request_logging_middleware)
app.include_router(router)
register_error_handlers(app)
