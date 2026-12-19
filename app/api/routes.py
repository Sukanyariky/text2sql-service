"""HTTP endpoints: the 'order counter' of the service."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.api.deps import get_service, require_api_key
from app.api.readiness import database_ready, llm_ready
from app.core.config import Settings, get_settings
from app.schemas.query import QueryRequest, QueryResponse
from app.services.text_to_sql import TextToSQLService

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    """Liveness: is the server process up? (No other checks.)"""
    return {"status": "ok"}


@router.get("/ready")
def ready(settings: Settings = Depends(get_settings)) -> JSONResponse:
    """Readiness: can we actually answer questions right now?"""
    checks = {
        "database": database_ready(settings.database_url),
        "llm": llm_ready(settings.ollama_base_url),
    }
    is_ready = all(checks.values())
    return JSONResponse(
        status_code=200 if is_ready else 503,
        content={"status": "ready" if is_ready else "not_ready", "checks": checks},
    )


@router.post(
    "/api/v1/query",
    response_model=QueryResponse,
    dependencies=[Depends(require_api_key)],  # key required for this endpoint only
)
async def query(
    request: QueryRequest,
    service: TextToSQLService = Depends(get_service),
) -> QueryResponse:
    """Answer a natural-language question with SQL and its results."""
    answer = await service.ask(request.question)
    return QueryResponse(
        question=answer.question,
        sql=answer.sql,
        columns=answer.result.columns,
        rows=answer.result.rows,
        row_count=len(answer.result.rows),
        truncated=answer.result.truncated,
    )
