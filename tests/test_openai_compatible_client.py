import asyncio
import json

import httpx
import pytest

from app.llm.base import LLMError
from app.llm.openai_compatible_client import OpenAICompatibleClient


def make_client(handler, api_key="test-key"):
    return OpenAICompatibleClient(
        base_url="https://example.test/v1",
        api_key=api_key,
        model="test-model",
        timeout_seconds=5,
        max_attempts=3,
        backoff_seconds=0,
        transport=httpx.MockTransport(handler),
    )


def ok_response(text):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def test_returns_text_and_sends_key_and_model():
    seen = {}

    def handler(request):
        seen["auth"] = request.headers["Authorization"]
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return ok_response("SELECT 1")

    result = asyncio.run(make_client(handler).generate("hi"))

    assert result == "SELECT 1"
    assert seen["auth"] == "Bearer test-key"
    assert seen["url"] == "https://example.test/v1/chat/completions"
    assert seen["body"]["model"] == "test-model"


def test_retries_after_rate_limit():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        return ok_response("SELECT 1")

    assert asyncio.run(make_client(handler).generate("hi")) == "SELECT 1"
    assert calls["n"] == 2


def test_does_not_retry_on_unauthorized():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(401, json={"error": "bad token"})

    with pytest.raises(LLMError, match="401"):
        asyncio.run(make_client(handler).generate("hi"))
    assert calls["n"] == 1


def test_missing_key_fails_without_calling_provider():
    def handler(request):
        raise AssertionError("should not be called")

    with pytest.raises(LLMError, match="LLM_API_KEY"):
        asyncio.run(make_client(handler, api_key="").generate("hi"))
