"""API tests: status codes, response shapes and access control, with no model or DB needed."""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_service
from app.core.config import Settings, get_settings
from app.db.client import DatabaseError, QueryResult
from app.llm.base import LLMError
from app.main import app
from app.services.text_to_sql import TextToSQLAnswer
from app.sql.validator import UnsafeSQLError

TEST_KEY = "test-key"


class FakeService:
    """Stands in for TextToSQLService: returns a fixed answer, or raises an error."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error

    async def ask(self, question: str) -> TextToSQLAnswer:
        if self.error:
            raise self.error
        return TextToSQLAnswer(
            question=question,
            sql="SELECT region FROM sales",
            result=QueryResult(columns=["region"], rows=[["East"]], truncated=False),
        )


def make_client(service=None, settings=None, send_key=True) -> TestClient:
    """A test client using a fake service, test settings, and (optionally) the test key."""
    app.dependency_overrides[get_service] = lambda: service or FakeService()
    app.dependency_overrides[get_settings] = lambda: settings or Settings(api_key=TEST_KEY)
    headers = {"X-API-Key": TEST_KEY} if send_key else {}
    return TestClient(app, headers=headers)


@pytest.fixture(autouse=True)
def reset_overrides():
    """After each test, remove the fakes so tests don't affect each other."""
    yield
    app.dependency_overrides.clear()


def test_health():
    response = make_client().get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_query_success():
    response = make_client().post("/api/v1/query", json={"question": "Regions?"})
    assert response.status_code == 200
    body = response.json()
    assert body["rows"] == [["East"]]
    assert body["row_count"] == 1


def test_short_question_returns_422():
    response = make_client().post("/api/v1/query", json={"question": "hi"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_unsafe_sql_returns_400():
    service = FakeService(error=UnsafeSQLError("Only SELECT queries are allowed."))
    response = make_client(service).post("/api/v1/query", json={"question": "Delete everything"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "unsafe_sql"


def test_llm_down_returns_503():
    service = FakeService(error=LLMError("Could not reach the model server."))
    response = make_client(service).post("/api/v1/query", json={"question": "Regions?"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "llm_unavailable"


def test_database_error_returns_500_without_details():
    service = FakeService(error=DatabaseError("The query could not be run on the database."))
    response = make_client(service).post("/api/v1/query", json={"question": "Regions?"})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "database_error"


def test_missing_api_key_returns_401():
    response = make_client(send_key=False).post("/api/v1/query", json={"question": "Regions?"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_wrong_api_key_returns_401():
    client = make_client(send_key=False)
    response = client.post(
        "/api/v1/query", json={"question": "Regions?"}, headers={"X-API-Key": "wrong"}
    )
    assert response.status_code == 401


def test_ready_returns_503_when_llm_is_unreachable():
    settings = Settings(
        llm_provider="ollama",
        api_key=TEST_KEY,
        database_url="sqlite://",  # in-memory database: always reachable
        ollama_base_url="http://127.0.0.1:9",  # nothing listens here
    )
    response = make_client(settings=settings).get("/ready")
    assert response.status_code == 503
    assert response.json()["checks"] == {"database": True, "llm": False}
