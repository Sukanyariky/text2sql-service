"""Application settings, loaded from environment variables or a .env file."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Every configurable value for the app lives here, in one place."""

    model_config = SettingsConfigDict(
        env_file=".env",  # read values from the .env file
        env_file_encoding="utf-8",
        extra="ignore",  # ignore unknown lines in .env
    )

    # Each line: name, type, default value.
    # The name matches the .env key (OLLAMA_MODEL -> ollama_model).
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"
    llm_timeout_seconds: float = 120.0
    llm_max_attempts: int = 3  # 1 try + up to 2 retries
    llm_retry_backoff_seconds: float = 1.0
    llm_provider: str = "ollama"  # "ollama" (local) or "openai_compatible" (hosted)
    llm_api_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    llm_api_key: str = ""
    llm_api_model: str = "gemini-3.8-flash"
    database_url: str = "sqlite:///file:data/sales.db?mode=ro&uri=true"
    sql_dialect: str = "sqlite"
    max_rows: int = 200
    api_key: str = ""  # empty = protection off (local development only)
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    """Read the settings once and reuse the same object everywhere."""
    return Settings()
