from functools import lru_cache

from app.ai.base import AIProvider, Embedder
from app.ai.claude_provider import ClaudeProvider
from app.ai.mock_provider import MockEmbedder, MockProvider
from app.ai.openai_provider import OpenAIEmbedder, OpenAIProvider
from app.config import get_settings


@lru_cache
def get_provider() -> AIProvider:
    settings = get_settings()
    if settings.ai_provider == "openai":
        return OpenAIProvider(settings)
    if settings.ai_provider == "claude":
        return ClaudeProvider(settings)
    return MockProvider()


@lru_cache
def get_embedder() -> Embedder:
    settings = get_settings()
    if settings.embedding_provider == "openai":
        return OpenAIEmbedder(settings)
    return MockEmbedder()
