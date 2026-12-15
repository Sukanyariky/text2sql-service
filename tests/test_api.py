"""API tests: correct status codes and response shapes, no model or DB needed."""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_service
from app.db.client import DatabaseError, QueryResult
from app.llm.base import LLMError
from app.main import app
from app.services.text_to_sql import TextToSQLAnswer
from app.sql.validator import UnsafeSQLError


class FakeService:
    """Stands in for TextToSQLService: returns a fixed answer, or raises an error."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error

    def ask(self, question: str) -> TextToSQLAnswer:
        if self.error:
            raise self.error
        return TextToSQLAnswer(
            question=question,
            sql="SELECT region FROM sales",
            result=QueryResult(columns=["region"], rows=[["East"]], truncated=False),
        )


def client_with(service: FakeService) -> TestClient:
    """A test client whose endpoints receive our fake service."""
    app.dependency_overrides[get_service] = lambda: service
    return TestClient(app)


@pytest.fixture(autouse=True)
def reset_overrides():
    """After each test, remove the fake so tests don't affect each other."""
    yield
    app.dependency_overrides.clear()


def test_health():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_query_success():
    response = client_with(FakeService()).post("/api/v1/query", json={"question": "Regions?"})
    assert response.status_code == 200
    body = response.json()
    assert body["rows"] == [["East"]]
    assert body["row_count"] == 1


def test_short_question_returns_422():
    response = client_with(FakeService()).post("/api/v1/query", json={"question": "hi"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_unsafe_sql_returns_400():
    service = FakeService(error=UnsafeSQLError("Only SELECT queries are allowed."))
    response = client_with(service).post("/api/v1/query", json={"question": "Delete everything"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "unsafe_sql"


def test_llm_down_returns_503():
    service = FakeService(error=LLMError("Could not reach the model server."))
    response = client_with(service).post("/api/v1/query", json={"question": "Regions?"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "llm_unavailable"


def test_database_error_returns_500_without_details():
    service = FakeService(error=DatabaseError("The query could not be run on the database."))
    response = client_with(service).post("/api/v1/query", json={"question": "Regions?"})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "database_error"