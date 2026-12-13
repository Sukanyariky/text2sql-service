"""The contract that every LLM provider must follow."""

from abc import ABC, abstractmethod


class LLMError(Exception):
    """Raised when the model cannot be reached or returns unusable output."""


class LLMClient(ABC):
    """Abstract 'socket' for language models.

    Any provider (Ollama, a hosted API, a fake one for tests) must implement
    generate(). The rest of the app depends only on this class.
    """

    @abstractmethod
    def generate(self, prompt: str) -> str:
        """Send a prompt to the model and return its text reply."""