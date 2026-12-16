"""Retry behaviour of OllamaClient, tested with a fake HTTP transport (no Ollama)."""

import asyncio

import httpx
import pytest

from app.llm.base import LLMError
from app.llm.ollama_client import OllamaClient


def make_client(replies: list, calls: list) -> OllamaClient:
    """A client whose 'network' returns the given replies in order, recording each call."""

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        reply = replies[len(calls) - 1]
        if isinstance(reply, Exception):
            raise reply
        return reply

    return OllamaClient(
        base_url="http://fake-ollama",
        model="test-model",
        timeout_seconds=5,
        max_attempts=3,
        backoff_seconds=0,                       # no real waiting in tests
        transport=httpx.MockTransport(handler),
    )


def ok(text: str = "SELECT 1") -> httpx.Response:
    return httpx.Response(200, json={"response": text})


def test_success_on_first_try():
    calls = []
    client = make_client([ok()], calls)
    assert asyncio.run(client.generate("hi")) == "SELECT 1"
    assert len(calls) == 1


def test_server_error_is_retried_then_succeeds():
    calls = []
    client = make_client([httpx.Response(503), ok()], calls)
    assert asyncio.run(client.generate("hi")) == "SELECT 1"
    assert len(calls) == 2                       # failed once, retried once


def test_connection_error_is_retried_up_to_the_limit():
    calls = []
    errors = [httpx.ConnectError("down")] * 3
    client = make_client(errors, calls)
    with pytest.raises(LLMError, match="Could not reach"):
        asyncio.run(client.generate("hi"))
    assert len(calls) == 3                       # bounded: exactly max_attempts


def test_client_error_is_not_retried():
    calls = []
    client = make_client([httpx.Response(404)], calls)
    with pytest.raises(LLMError, match="status 404"):
        asyncio.run(client.generate("hi"))
    assert len(calls) == 1                       # 4xx: no point retrying


def test_timeout_is_not_retried():
    calls = []
    client = make_client([httpx.ReadTimeout("slow")], calls)
    with pytest.raises(LLMError, match="did not respond"):
        asyncio.run(client.generate("hi"))
    assert len(calls) == 1