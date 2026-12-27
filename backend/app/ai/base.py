"""The small contract that every AI provider follows."""

from collections.abc import AsyncGenerator
from dataclasses import dataclass
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

from app.schemas import ChatMessage

T = TypeVar("T", bound=BaseModel)


class AIError(Exception):
    """An AI problem with a message that is safe to show to the user."""


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class ToolResult:
    call_id: str
    content: str
    is_error: bool = False


@dataclass
class AgentTurn:
    text: str
    tool_calls: list[ToolCall]


class AgentSession(Protocol):
    async def next(self, results: list[ToolResult]) -> AgentTurn: ...


class AIProvider(Protocol):
    name: str
    model: str

    def stream(self, system: str, messages: list[ChatMessage]) -> AsyncGenerator[str]: ...

    async def structured(self, system: str, user: str, schema: type[T]) -> T: ...

    def start_agent(self, system: str, user: str, tools: list[Tool]) -> AgentSession: ...


class Embedder(Protocol):
    model: str
    # Each model has its own scale, so the limit belongs to the model.
    min_similarity: float

    async def embed(self, texts: list[str]) -> list[list[float]]: ...
