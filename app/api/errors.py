"""Turns internal errors into clear, consistent JSON error responses."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.db.client import DatabaseError
from app.llm.base import LLMError
from app.sql.generator import SQLGenerationError
from app.sql.validator import UnsafeSQLError

logger = logging.getLogger(__name__)

_HTTP_CODES = {401: "unauthorized", 403: "forbidden", 404: "not_found", 405: "method_not_allowed"}


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    """Every error, everywhere, has this same shape."""
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


def register_error_handlers(app: FastAPI) -> None:
    """Tell FastAPI which status code and message to use for each error type."""

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        problems = "; ".join(
            f"{'.'.join(str(part) for part in err['loc'][1:])}: {err['msg']}"
            for err in exc.errors()
        )
        return error_response(422, "invalid_request", problems)

    @app.exception_handler(UnsafeSQLError)
    async def unsafe_sql(request: Request, exc: UnsafeSQLError) -> JSONResponse:
        return error_response(400, "unsafe_sql", f"The generated query was blocked: {exc}")

    @app.exception_handler(SQLGenerationError)
    async def generation_failed(request: Request, exc: SQLGenerationError) -> JSONResponse:
        return error_response(
            422, "sql_generation_failed", "Could not turn the question into SQL. Try rephrasing it."
        )

    @app.exception_handler(LLMError)
    async def llm_unavailable(request: Request, exc: LLMError) -> JSONResponse:
        logger.error("LLM error: %s", exc)
        return error_response(
            503, "llm_unavailable", "The language model is unavailable. Please try again shortly."
        )

    @app.exception_handler(DatabaseError)
    async def database_error(request: Request, exc: DatabaseError) -> JSONResponse:
        logger.error("Database error: %s", exc.__cause__)
        return error_response(500, "database_error", "The database could not answer this query.")

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _HTTP_CODES.get(exc.status_code, "http_error")
        return error_response(exc.status_code, code, str(exc.detail))

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unexpected error")
        return error_response(500, "internal_error", "Something went wrong on our side.")
