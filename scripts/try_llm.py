"""Manual check: send one prompt to the real local model."""

from app.core.config import get_settings
from app.llm.ollama_client import OllamaClient

settings = get_settings()
client = OllamaClient(
    base_url=settings.ollama_base_url,
    model=settings.ollama_model,
    timeout_seconds=settings.llm_timeout_seconds,
)

print("Model:", client.model_name)
print("Reply:", client.generate("Reply with exactly one word: hello"))