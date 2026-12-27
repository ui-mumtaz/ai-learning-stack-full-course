import json
from collections.abc import AsyncGenerator, Iterator
from contextlib import contextmanager
from typing import Any

import openai
from pydantic import ValidationError

from app.ai.base import AgentTurn, AIError, T, Tool, ToolCall, ToolResult
from app.config import Settings
from app.models import EMBEDDING_SIZE
from app.schemas import ChatMessage


@contextmanager
def friendly_errors() -> Iterator[None]:
    """Turn SDK errors into short messages. Never pass the raw error to the browser."""
    try:
        yield
    except openai.AuthenticationError as error:
        raise AIError("OpenAI did not accept the API key. Check OPENAI_API_KEY in .env.") from error
    except openai.RateLimitError as error:
        raise AIError("OpenAI rate limit or credit limit reached. Try again later.") from error
    except openai.APITimeoutError as error:
        raise AIError("OpenAI took too long to answer. Try again.") from error
    except openai.APIConnectionError as error:
        raise AIError("Could not reach OpenAI. Check your internet connection.") from error
    except openai.APIError as error:
        raise AIError("OpenAI could not complete the request.") from error


def make_client(settings: Settings) -> openai.AsyncOpenAI:
    key = settings.openai_api_key.get_secret_value()
    if not key:
        raise AIError("OPENAI_API_KEY is empty. Add it to .env or use the mock provider.")
    return openai.AsyncOpenAI(api_key=key, timeout=settings.ai_timeout_seconds, max_retries=2)


class OpenAIProvider:
    name = "openai"

    def __init__(self, settings: Settings, client: openai.AsyncOpenAI | None = None):
        self.model = settings.openai_model
        self.client = client or make_client(settings)
        # store=False: OpenAI does not keep the response for later requests.
        self.options: dict[str, Any] = {
            "model": self.model,
            "store": False,
            "max_output_tokens": settings.max_output_tokens,
        }
        if settings.openai_reasoning_effort:
            self.options["reasoning"] = {"effort": settings.openai_reasoning_effort}

    async def stream(self, system: str, messages: list[ChatMessage]) -> AsyncGenerator[str]:
        with friendly_errors():
            events = await self.client.responses.create(
                **self.options,
                instructions=system,
                input=[message.model_dump() for message in messages],
                stream=True,
            )
            async with events:
                async for event in events:
                    if event.type in ("response.output_text.delta", "response.refusal.delta"):
                        yield event.delta
                    elif event.type == "response.incomplete":
                        raise AIError("The answer was cut off because it reached the length limit.")
                    elif event.type in ("response.failed", "error"):
                        raise AIError("OpenAI stopped before the answer was complete.")

    async def structured(self, system: str, user: str, schema: type[T]) -> T:
        with friendly_errors():
            try:
                response = await self.client.responses.parse(
                    **self.options, instructions=system, input=user, text_format=schema
                )
            except ValidationError as error:
                raise AIError("The model returned data in the wrong shape. Try again.") from error
        if response.output_parsed is None:
            raise AIError("The model did not return a complete result. Try again.")
        return response.output_parsed

    def start_agent(self, system: str, user: str, tools: list[Tool]) -> "OpenAIAgentSession":
        return OpenAIAgentSession(self, system, user, tools)


class OpenAIAgentSession:
    def __init__(self, provider: OpenAIProvider, system: str, user: str, tools: list[Tool]):
        self.provider = provider
        self.system = system
        self.items: list[Any] = [{"role": "user", "content": user}]
        self.tools = [
            {
                "type": "function",
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
                "strict": True,
            }
            for tool in tools
        ]

    async def next(self, results: list[ToolResult]) -> AgentTurn:
        self.items += [
            {
                "type": "function_call_output",
                "call_id": result.call_id,
                "output": result.content,
            }
            for result in results
        ]
        with friendly_errors():
            response = await self.provider.client.responses.create(
                **self.provider.options,
                instructions=self.system,
                input=self.items,
                tools=self.tools,
            )
        if response.status != "completed":
            raise AIError("The agent's answer was not complete. Try again.")
        # Send every item back next time, including the encrypted reasoning items.
        self.items += response.output
        calls = [
            ToolCall(item.call_id, item.name, json.loads(item.arguments))
            for item in response.output
            if item.type == "function_call"
        ]
        return AgentTurn(response.output_text, calls)


class OpenAIEmbedder:
    def __init__(self, settings: Settings, client: openai.AsyncOpenAI | None = None):
        self.model = settings.openai_embedding_model
        self.min_similarity = settings.min_similarity
        self.client = client or make_client(settings)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        with friendly_errors():
            response = await self.client.embeddings.create(
                model=self.model, input=texts, dimensions=EMBEDDING_SIZE
            )
        return [item.embedding for item in response.data]
