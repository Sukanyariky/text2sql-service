"""Client for any hosted model that uses the OpenAI chat-completions format
(GitHub Models, Groq, Gemini, OpenAI, ...)."""

import asyncio

import httpx

from app.llm.base import LLMClient, LLMError

MAX_RETRY_AFTER_SECONDS = 30.0


class OpenAICompatibleClient(LLMClient):
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout_seconds: float = 60.0,
        max_attempts: int = 3,
        backoff_seconds: float = 1.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model = model
        self._timeout = timeout_seconds
        self._max_attempts = max(1, max_attempts)
        self._backoff = backoff_seconds
        self._transport = transport

    @property
    def model_name(self) -> str:
        return self._model

    async def generate(self, prompt: str) -> str:
        if not self._api_key:
            raise LLMError("LLM_API_KEY is not set for the hosted model provider.")

        payload = {
            "model": self._model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
        }
        headers = {"Authorization": f"Bearer {self._api_key}"}

        response = await self._post_with_retries(
            f"{self._base_url}/chat/completions", payload, headers
        )
        try:
            content = response.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMError(
                "Unexpected response format from the model provider "
                f"(url={str(response.url)!r}, "
                f"content-type={response.headers.get('content-type')!r}, "
                f"body starts with {response.text[:200]!r})."
            ) from exc
        return content or ""

    async def _post_with_retries(self, url: str, payload: dict, headers: dict) -> httpx.Response:
        async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
            for attempt in range(1, self._max_attempts + 1):
                is_last = attempt == self._max_attempts
                try:
                    response = await client.post(url, json=payload, headers=headers)
                except httpx.TimeoutException as exc:
                    # Don't retry: the user is already waiting too long.
                    raise LLMError(f"Model provider timed out after {self._timeout}s.") from exc
                except httpx.TransportError as exc:
                    if is_last:
                        raise LLMError(f"Could not reach the model provider: {exc}") from exc
                    await asyncio.sleep(self._backoff * attempt)
                    continue

                if response.status_code == 200:
                    return response

                # 429 = rate limit, 5xx = provider trouble -> worth another try.
                retryable = response.status_code == 429 or response.status_code >= 500
                if retryable and not is_last:
                    await asyncio.sleep(self._wait_seconds(response, attempt))
                    continue

                # 401 (bad token), 404 (wrong model) etc. -> retrying won't help.
                raise LLMError(
                    f"Model provider returned status {response.status_code}: {response.text[:200]}"
                )
        raise LLMError("Model provider request failed.")

    def _wait_seconds(self, response: httpx.Response, attempt: int) -> float:
        """Respect the provider's 'Retry-After' hint, capped so we never wait forever."""
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return min(float(retry_after), MAX_RETRY_AFTER_SECONDS)
            except ValueError:
                pass
        return self._backoff * attempt
