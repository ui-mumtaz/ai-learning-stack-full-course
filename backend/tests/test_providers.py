"""The real SDKs, but with a fake server. These tests need no key and cost nothing.

They prove that our requests and our parsing fit together. They do not prove
that a live model gives good answers.
"""

import asyncio
import json

import anthropic
import httpx
import httpx2
import openai
import pytest

from app.agent import TOOLS
from app.ai.base import AIError, ToolResult
from app.ai.claude_provider import ClaudeProvider
from app.ai.openai_provider import OpenAIEmbedder, OpenAIProvider
from app.config import Settings
from app.schemas import ChatMessage, PlanIn

PLAN = {"title": "T", "goal": "G", "tasks": [{"day": 1, "title": "Read", "minutes": 20}]}
QUESTION = [ChatMessage(role="user", content="Hi")]
SETTINGS = Settings(_env_file=None)


class FakeServer:
    """The OpenAI SDK uses httpx. The Anthropic SDK uses the newer httpx2."""

    def __init__(self, *replies):
        self.http = httpx
        self.replies = list(replies)
        self.requests = []

    def __call__(self, request):
        self.requests.append(json.loads(request.content))
        reply = self.replies.pop(0)
        if isinstance(reply, int):
            error = {"message": "secret detail", "type": "x"}
            return self.http.Response(reply, json={"error": error})
        if isinstance(reply, list):
            body = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in reply)
            return self.http.Response(200, text=body, headers={"content-type": "text/event-stream"})
        return self.http.Response(200, json=reply)

    def make(self, sdk_client, http):
        self.http = http
        fake = http.AsyncClient(transport=http.MockTransport(self))
        return sdk_client(api_key="test", http_client=fake, max_retries=0)

    def openai(self):
        return self.make(openai.AsyncOpenAI, httpx)

    def claude(self):
        return self.make(anthropic.AsyncAnthropic, httpx2)


def collect(provider):
    async def run():
        return [part async for part in provider.stream("Rules", QUESTION)]

    return asyncio.run(run())


# --- OpenAI ---


def openai_response(*output, status="completed"):
    return {
        "id": "r", "object": "response", "created_at": 0, "model": "m", "status": status,
        "output": list(output), "parallel_tool_calls": True, "tool_choice": "auto", "tools": [],
    }


def openai_text(text):
    return {
        "id": "m", "type": "message", "role": "assistant", "status": "completed",
        "content": [{"type": "output_text", "text": text, "annotations": []}],
    }


def openai_delta(text):
    return {
        "type": "response.output_text.delta", "delta": text, "item_id": "m",
        "output_index": 0, "content_index": 0, "sequence_number": 1, "logprobs": [],
    }


def test_openai_stream():
    server = FakeServer([openai_delta("Hel"), openai_delta("lo")])
    assert collect(OpenAIProvider(SETTINGS, server.openai())) == ["Hel", "lo"]
    sent = server.requests[0]
    assert sent["store"] is False
    assert sent["instructions"] == "Rules"
    assert sent["input"] == [{"role": "user", "content": "Hi"}]


def test_openai_cut_off_answer_is_an_error():
    end = {
        "type": "response.incomplete", "sequence_number": 2,
        "response": openai_response(status="incomplete"),
    }
    with pytest.raises(AIError, match="cut off"):
        collect(OpenAIProvider(SETTINGS, FakeServer([openai_delta("Hel"), end]).openai()))


def test_openai_structured():
    server = FakeServer(openai_response(openai_text(json.dumps(PLAN))))
    provider = OpenAIProvider(SETTINGS, server.openai())
    result = asyncio.run(provider.structured("Rules", "{}", PlanIn))
    assert result == PlanIn.model_validate(PLAN)
    assert server.requests[0]["text"]["format"]["strict"] is True


def test_openai_wrong_shape_is_an_error():
    server = FakeServer(openai_response(openai_text('{"title": "only"}')))
    provider = OpenAIProvider(SETTINGS, server.openai())
    with pytest.raises(AIError, match="wrong shape"):
        asyncio.run(provider.structured("Rules", "{}", PlanIn))


def test_openai_agent_sends_back_reasoning_and_tool_result():
    reasoning = {"id": "rs", "type": "reasoning", "summary": [], "encrypted_content": "abc"}
    tool_call = {
        "id": "fc", "type": "function_call", "call_id": "c1", "name": "list_tasks",
        "arguments": "{}", "status": "completed",
    }
    server = FakeServer(
        openai_response(reasoning, tool_call), openai_response(openai_text("Done"))
    )
    session = OpenAIProvider(SETTINGS, server.openai()).start_agent("Rules", "Help", TOOLS)

    async def run():
        first = await session.next([])
        return first, await session.next([ToolResult("c1", "[]")])

    first, second = asyncio.run(run())
    assert (first.tool_calls[0].id, first.tool_calls[0].name) == ("c1", "list_tasks")
    assert (second.text, second.tool_calls) == ("Done", [])
    history = server.requests[1]["input"]
    assert [item.get("type") for item in history] == [
        None, "reasoning", "function_call", "function_call_output",
    ]
    assert history[1]["encrypted_content"] == "abc"


def test_openai_embeddings():
    server = FakeServer(
        {
            "object": "list", "model": "m", "usage": {"prompt_tokens": 1, "total_tokens": 1},
            "data": [{"object": "embedding", "index": 0, "embedding": [0.5, 0.5]}],
        }
    )
    assert asyncio.run(OpenAIEmbedder(SETTINGS, server.openai()).embed(["a"])) == [[0.5, 0.5]]


# --- Claude ---


def claude_response(*content, stop_reason="end_turn"):
    return {
        "id": "msg", "type": "message", "role": "assistant", "model": "m",
        "content": list(content), "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }


def claude_events(*parts, stop_reason="end_turn"):
    start = claude_response(stop_reason=None)
    return [
        {"type": "message_start", "message": start},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        *[
            {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": p}}
            for p in parts
        ],
        {"type": "content_block_stop", "index": 0},
        {
            "type": "message_delta", "usage": {"output_tokens": 2},
            "delta": {"stop_reason": stop_reason, "stop_sequence": None},
        },
        {"type": "message_stop"},
    ]


def test_claude_stream():
    server = FakeServer(claude_events("Hel", "lo"))
    assert collect(ClaudeProvider(SETTINGS, server.claude())) == ["Hel", "lo"]
    assert server.requests[0]["system"] == "Rules"


def test_claude_cut_off_answer_is_an_error():
    server = FakeServer(claude_events("Hel", stop_reason="max_tokens"))
    with pytest.raises(AIError, match="before the answer was complete"):
        collect(ClaudeProvider(SETTINGS, server.claude()))


def test_claude_structured():
    server = FakeServer(claude_response({"type": "text", "text": json.dumps(PLAN)}))
    provider = ClaudeProvider(SETTINGS, server.claude())
    result = asyncio.run(provider.structured("Rules", "{}", PlanIn))
    assert result == PlanIn.model_validate(PLAN)
    assert server.requests[0]["output_config"]["format"]["type"] == "json_schema"


def test_claude_agent_sends_back_tool_result():
    tool_call = {"type": "tool_use", "id": "c1", "name": "list_tasks", "input": {}}
    server = FakeServer(
        claude_response(tool_call, stop_reason="tool_use"),
        claude_response({"type": "text", "text": "Done"}),
    )
    session = ClaudeProvider(SETTINGS, server.claude()).start_agent("Rules", "Help", TOOLS)

    async def run():
        first = await session.next([])
        return first, await session.next([ToolResult("c1", "bad", is_error=True)])

    first, second = asyncio.run(run())
    assert first.tool_calls[0].name == "list_tasks"
    assert second.text == "Done"
    history = server.requests[1]["messages"]
    assert [message["role"] for message in history] == ["user", "assistant", "user"]
    assert history[2]["content"][0]["is_error"] is True


# --- both ---


@pytest.mark.parametrize("status", [401, 429, 500])
@pytest.mark.parametrize("name", ["openai", "claude"])
def test_errors_are_safe_to_show(name, status):
    server = FakeServer(status)
    if name == "openai":
        provider = OpenAIProvider(SETTINGS, server.openai())
    else:
        provider = ClaudeProvider(SETTINGS, server.claude())
    with pytest.raises(AIError) as caught:
        collect(provider)
    assert "secret detail" not in str(caught.value)


@pytest.mark.parametrize("provider", [OpenAIProvider, ClaudeProvider])
def test_missing_key_has_a_clear_message(provider):
    with pytest.raises(AIError, match="API_KEY is empty"):
        provider(SETTINGS)
