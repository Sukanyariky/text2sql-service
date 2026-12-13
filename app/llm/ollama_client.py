"""LLMClient implementation that talks to a local Ollama server over HTTP."""

import httpx

from app.llm.base import LLMClient, LLMError


class OllamaClient(LLMClient):
    """Sends prompts to Ollama's /api/generate endpoint."""

    def __init__(self, base_url: str, model: str, timeout_seconds: float) -> None:
        # A leading underscore marks an internal detail (encapsulation).
        self._url = f"{base_url.rstrip('/')}/api/generate"
        self._model = model
        self._timeout = timeout_seconds

    @property
    def model_name(self) -> str:
        """Which model this client uses (handy for logging later)."""
        return self._model

    def generate(self, prompt: str) -> str:
        payload = {
            "model": self._model,
            "prompt": prompt,
            "stream": False,                  # wait for the complete answer
            "options": {"temperature": 0},    # same question -> same answer
        }

        try:
            response = httpx.post(self._url, json=payload, timeout=self._timeout)
            response.raise_for_status()       # turn 4xx/5xx replies into errors
            data = response.json()
        except httpx.TimeoutException as exc:
            raise LLMError(
                f"Model did not respond within {self._timeout} seconds."
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise LLMError(
                f"Model server returned an error (status {exc.response.status_code})."
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMError("Could not reach the model server.") from exc
        except ValueError as exc:             # reply body was not valid JSON
            raise LLMError("Model server returned invalid JSON.") from exc

        text = data.get("response") if isinstance(data, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise LLMError("Model returned an empty or unexpected response.")
        return text.strip()