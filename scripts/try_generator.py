"""Manual check for SQLGenerator: first with a fake LLM, then the real one."""

from app.core.config import get_settings
from app.llm.base import LLMClient
from app.llm.ollama_client import OllamaClient
from app.sql.generator import SQLGenerator

SCHEMA = """
Table sales:
  product (TEXT)
  sales (REAL)
  region (TEXT)
"""


class FakeLLM(LLMClient):
    """Pretends to be a model: always gives the same messy reply."""

    def generate(self, prompt: str) -> str:
        return "```sql\nSELECT region, SUM(sales) FROM sales GROUP BY region;\n```"


# 1) Fake LLM: no Ollama needed, instant, always the same answer.
fake_generator = SQLGenerator(llm=FakeLLM())
print("--- Prompt sent to the model ---")
print(fake_generator.build_prompt("Total sales by region?", SCHEMA))
print("\nFake LLM ->", fake_generator.generate("Total sales by region?", SCHEMA))

# 2) Real LLM: the SAME SQLGenerator code, a different LLMClient plugged in.
settings = get_settings()
real_llm = OllamaClient(
    base_url=settings.ollama_base_url,
    model=settings.ollama_model,
    timeout_seconds=settings.llm_timeout_seconds,
)
real_generator = SQLGenerator(llm=real_llm)
print("Real LLM ->", real_generator.generate("Which region has the highest total sales?", SCHEMA))