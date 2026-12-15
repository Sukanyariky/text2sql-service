"""Creates the FastAPI application."""

from fastapi import FastAPI

from app.api.errors import register_error_handlers
from app.api.routes import router

app = FastAPI(
    title="Text-to-SQL Service",
    version="0.2.0",
    description="Ask questions about your data in plain English; get safe, validated SQL and results.",
)
app.include_router(router)
register_error_handlers(app)