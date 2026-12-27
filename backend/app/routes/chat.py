from collections.abc import AsyncIterator
from contextlib import aclosing
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.sse import EventSourceResponse, ServerSentEvent

from app import prompts
from app.ai.base import AIProvider
from app.ai.factory import get_provider
from app.schemas import ChatMessage, ChatRequest
from app.streaming import CloseAtEnd, Events, safe_stream

router = APIRouter(prefix="/api", tags=["chat"])


async def chat_events(
    provider: AIProvider, messages: list[ChatMessage]
) -> Events:
    async with aclosing(provider.stream(prompts.CHAT, messages)) as parts:
        async for text in parts:
            yield "delta", {"text": text}
    yield "done", {}


@router.post("/chat", response_class=EventSourceResponse)
async def chat(
    request: ChatRequest,
    provider: Annotated[AIProvider, Depends(get_provider)],
    cleanup: CloseAtEnd,
) -> AsyncIterator[ServerSentEvent]:
    async for event in safe_stream(chat_events(provider, request.messages), cleanup):
        yield event
