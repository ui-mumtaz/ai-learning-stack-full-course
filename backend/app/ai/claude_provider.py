from collections.abc import AsyncGenerator, Iterator
from contextlib import contextmanager
from typing import Any

import anthropic
from pydantic import ValidationError

from app.ai.base import AgentTurn, AIError, T, Tool, ToolCall, ToolResult
from app.config import Settings
from app.schemas import ChatMessage


@contextmanager
def friendly_errors() -> Iterator[None]:
    try:
        yield
    except anthropic.AuthenticationError as error:
        raise AIError("Claude did not accept the key. Check ANTHROPIC_API_KEY in .env.") from error
    except anthropic.RateLimitError as error:
        raise AIError("Claude rate limit reached. Try again later.") from error
    except anthropic.APITimeoutError as error:
        raise AIError("Claude took too long to answer. Try again.") from error
    except anthropic.APIConnectionError as error:
        raise AIError("Could not reach Claude. Check your internet connection.") from error
    except anthropic.APIError as error:
        raise AIError("Claude could not complete the request.") from error


class ClaudeProvider:
    name = "claude"

    def __init__(self, settings: Settings, client: anthropic.AsyncAnthropic | None = None):
        key = settings.anthropic_api_key.get_secret_value()
        if client is None and not key:
            raise AIError("ANTHROPIC_API_KEY is empty. Add it to .env or use the mock provider.")
        self.model = settings.anthropic_model
        self.client = client or anthropic.AsyncAnthropic(
            api_key=key, timeout=settings.ai_timeout_seconds, max_retries=2
        )
        self.options: dict[str, Any] = {
            "model": self.model,
            "max_tokens": settings.max_output_tokens,
        }

    async def stream(self, system: str, messages: list[ChatMessage]) -> AsyncGenerator[str]:
        with friendly_errors():
            async with self.client.messages.stream(
                **self.options,
                system=system,
                messages=[message.model_dump() for message in messages],
            ) as events:
                async for text in events.text_stream:
                    yield text
                final = await events.get_final_message()
        if final.stop_reason != "end_turn":
            raise AIError("Claude stopped before the answer was complete.")

    async def structured(self, system: str, user: str, schema: type[T]) -> T:
        with friendly_errors():
            try:
                response = await self.client.messages.parse(
                    **self.options,
                    system=system,
                    messages=[{"role": "user", "content": user}],
                    output_format=schema,
                )
            except ValidationError as error:
                raise AIError("The model returned data in the wrong shape. Try again.") from error
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise AIError("The model did not return a complete result. Try again.")
        return response.parsed_output

    def start_agent(self, system: str, user: str, tools: list[Tool]) -> "ClaudeAgentSession":
        return ClaudeAgentSession(self, system, user, tools)


class ClaudeAgentSession:
    def __init__(self, provider: ClaudeProvider, system: str, user: str, tools: list[Tool]):
        self.provider = provider
        self.system = system
        self.messages: list[Any] = [{"role": "user", "content": user}]
        self.tools = [
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.parameters,
                "strict": True,
            }
            for tool in tools
        ]

    async def next(self, results: list[ToolResult]) -> AgentTurn:
        if results:
            self.messages.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": result.call_id,
                            "content": result.content,
                            "is_error": result.is_error,
                        }
                        for result in results
                    ],
                }
            )
        with friendly_errors():
            response = await self.provider.client.messages.create(
                **self.provider.options,
                system=self.system,
                messages=self.messages,
                tools=self.tools,
            )
        if response.stop_reason not in ("end_turn", "tool_use"):
            raise AIError("The agent's answer was not complete. Try again.")
        self.messages.append({"role": "assistant", "content": response.content})
        text = "".join(block.text for block in response.content if block.type == "text")
        calls = [
            ToolCall(block.id, block.name, dict(block.input))
            for block in response.content
            if block.type == "tool_use"
        ]
        return AgentTurn(text, calls)
