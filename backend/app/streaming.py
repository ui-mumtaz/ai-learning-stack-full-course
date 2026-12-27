import logging
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import AsyncExitStack, aclosing
from typing import Annotated, Any

from fastapi import Depends
from fastapi.sse import ServerSentEvent

from app.ai.base import AIError

log = logging.getLogger("stackmentor")


Events = AsyncGenerator[tuple[str, dict[str, Any]]]


async def close_at_end() -> AsyncIterator[AsyncExitStack]:
    """Closes everything on the stack when the request ends, also when the user leaves early."""
    async with AsyncExitStack() as stack:
        yield stack


CloseAtEnd = Annotated[AsyncExitStack, Depends(close_at_end)]


async def safe_stream(events: Events, cleanup: AsyncExitStack) -> AsyncIterator[ServerSentEvent]:
    """After the first byte we cannot send a 502, so problems travel as an 'error' event."""
    # Without this line, the Stop button leaves the connection to the AI provider open.
    await cleanup.enter_async_context(aclosing(events))
    try:
        async for name, data in events:
            yield ServerSentEvent(event=name, data=data)
    except AIError as error:
        log.warning("AI error: %s", error)
        yield ServerSentEvent(event="error", data={"message": str(error)})
    except Exception:
        log.exception("Stream failed")
        yield ServerSentEvent(event="error", data={"message": "Something went wrong. Try again."})
