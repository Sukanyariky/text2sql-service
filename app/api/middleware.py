"""Middleware: gives every request an ID and logs one summary line per request."""

import logging
import time
import uuid

from fastapi import Request

from app.core.logging import request_id_var

logger = logging.getLogger("app.request")


async def request_logging_middleware(request: Request, call_next):
    """Runs around every request: assign an ID, time it, log a summary."""
    incoming_id = request.headers.get("X-Request-ID", "")[:64]   # reuse caller's ID if given
    request_id = incoming_id or uuid.uuid4().hex[:12]
    token = request_id_var.set(request_id)
    start = time.perf_counter()
    status_code = 500                                             # if something crashes
    try:
        response = await call_next(request)                       # run the actual endpoint
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id              # give the ID back to the caller
        return response
    finally:
        logger.info(
            "request completed",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": status_code,
                "duration_ms": round((time.perf_counter() - start) * 1000, 1),
            },
        )
        request_id_var.reset(token)