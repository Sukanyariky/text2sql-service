"""LLMClient implementation that talks to a local Ollama server over HTTP (async)."""

import asyncio

import httpx

from app.llm.base import LLMClient, LLMError


class OllamaClient(LLMClient):
    """Sends prompts to Ollama's /api/generate endpoint, retrying transient failures."""

    def __init__(
        self,
        base_url: str,
        model: str,
        timeout_seconds: float,
        max_attempts: int = 3,
        backoff_seconds: float = 1.0,
        transport: httpx.AsyncBaseTransport | None = None,   # tests can inject a fake
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/api/generate"
        self._model = model
        self._timeout = timeout_seconds
        self._max_attempts = max(1, max_attempts)
        self._backoff = backoff_seconds
        self._transport = transport

    @property
    def model_name(self) -> str:
        return self._model

    async def generate(self, prompt: str) -> str:
        payload = {
            "model": self._model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0},
        }
        response = await self._post_with_retries(payload)

        try:
            data = response.json()
        except ValueError as exc:
            raise LLMError("Model server returned invalid JSON.") from exc

        text = data.get("response") if isinstance(data, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise LLMError("Model returned an empty or unexpected response.")
        return text.strip()

    async def _post_with_retries(self, payload: dict) -> httpx.Response:
        """POST to Ollama; retry connection errors and 5xx replies with backoff."""
        for attempt in range(1, self._max_attempts + 1):
            is_last_attempt = attempt == self._max_attempts
            try:
                async with httpx.AsyncClient(
                    timeout=self._timeout, transport=self._transport
                ) as client:
                    response = await client.post(self._url, json=payload)
            except httpx.TimeoutException as exc:
                # Not retried: the model already took the full timeout.
                raise LLMError(
                    f"Model did not respond within {self._timeout} seconds."
                ) from exc
            except httpx.TransportError as exc:
                # Connection problems: worth another try, unless this was the last one.
                if is_last_attempt:
                    raise LLMError("Could not reach the model server.") from exc
                await asyncio.sleep(self._backoff * attempt)
                continue

            if response.status_code >= 500 and not is_last_attempt:
                await asyncio.sleep(self._backoff * attempt)   # server hiccup: retry
                continue
            if response.status_code >= 400:
                # 4xx (e.g. model not found) or the final 5xx: give up with a clear error.
                raise LLMError(
                    f"Model server returned an error (status {response.status_code})."
                )
            return response

        raise LLMError("Could not reach the model server.")   # safety net