"""HTTP endpoints: the 'order counter' of the service."""

from fastapi import APIRouter, Depends

from app.api.deps import get_service
from app.schemas.query import QueryRequest, QueryResponse
from app.services.text_to_sql import TextToSQLService

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    """Liveness check: is the server process up?"""
    return {"status": "ok"}


@router.post("/api/v1/query", response_model=QueryResponse)
def query(
    request: QueryRequest,
    service: TextToSQLService = Depends(get_service),
) -> QueryResponse:
    """Answer a natural-language question with SQL and its results."""
    answer = service.ask(request.question)
    return QueryResponse(
        question=answer.question,
        sql=answer.sql,
        columns=answer.result.columns,
        rows=answer.result.rows,
        row_count=len(answer.result.rows),
        truncated=answer.result.truncated,
    )