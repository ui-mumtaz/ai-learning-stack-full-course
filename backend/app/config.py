from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    ai_provider: Literal["mock", "openai", "claude"] = "mock"
    embedding_provider: Literal["mock", "openai"] = "mock"

    openai_api_key: SecretStr = SecretStr("")
    openai_model: str = "gpt-6-luna"
    openai_reasoning_effort: str = "low"
    openai_embedding_model: str = "text-embedding-3-small"

    anthropic_api_key: SecretStr = SecretStr("")
    anthropic_model: str = "claude-haiku-5-5"

    database_url: str = (
        "postgresql+psycopg://stackmentor:stackmentor@127.0.0.1:5440/stackmentor"
    )

    ai_timeout_seconds: float = 60
    max_output_tokens: int = 4000
    max_note_bytes: int = 200_000
    search_results: int = 4
    min_similarity: float = 0.25
    agent_max_steps: int = 5
    agent_max_proposals: int = 3


@lru_cache
def get_settings() -> Settings:
    return Settings()
