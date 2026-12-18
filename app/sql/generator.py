"""Turns a natural-language question into a SQL string using an LLM."""

import re

from app.llm.base import LLMClient

PROMPT_VERSION = "v2"   # bump this whenever the prompt text changes

PROMPT_TEMPLATE = """You are a text-to-SQL assistant.

Database: {dialect}
Schema:
{schema}

Rules:
- Write exactly one SELECT query that answers the question.
- Use only the tables and columns listed in the schema.
- When a column lists its values, use exactly one of those values (they are case-sensitive).
- Never modify data (no INSERT, UPDATE, DELETE, DROP, ALTER or CREATE).
- Return only the SQL query, with no explanation and no Markdown.

Question: {question}
SQL:"""

# Finds SQL inside ```sql ... ``` fences, if the model added them.
_FENCE_PATTERN = re.compile(r"```(?:sql)?\s*(.*?)```", re.IGNORECASE | re.DOTALL)


class SQLGenerationError(Exception):
    """Raised when the model's reply does not contain usable SQL."""


class SQLGenerator:
    """Builds the prompt, asks the LLM, and cleans up the reply."""

    def __init__(self, llm: LLMClient, dialect: str = "SQLite") -> None:
        self._llm = llm            # injected: any LLMClient works, real or fake
        self._dialect = dialect    # SQLite now, PostgreSQL in Phase 4

    async def generate(self, question: str, schema: str) -> str:
        """The full job: prompt -> model -> clean SQL."""
        prompt = self.build_prompt(question, schema)
        raw_reply = await self._llm.generate(prompt)
        return self.clean_sql(raw_reply)

    def build_prompt(self, question: str, schema: str) -> str:
        """Fill the template's {blanks} with real values."""
        return PROMPT_TEMPLATE.format(
            dialect=self._dialect,
            schema=schema.strip(),
            question=question.strip(),
        )

    @staticmethod
    def clean_sql(raw_reply: str) -> str:
        """Strip the decoration models often add around SQL."""
        text = raw_reply.strip()

        match = _FENCE_PATTERN.search(text)    # ```sql ... ``` -> keep the inside
        if match:
            text = match.group(1).strip()

        if text.upper().startswith("SQL:"):    # "SQL: SELECT ..." -> "SELECT ..."
            text = text[4:].strip()

        text = text.rstrip(";").strip()         # drop trailing semicolons

        if not text:
            raise SQLGenerationError("The model did not return any SQL.")
        return text