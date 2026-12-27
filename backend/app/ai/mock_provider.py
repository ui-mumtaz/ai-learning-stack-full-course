"""A fake AI. It needs no key and costs nothing. Its answers are fixed rules, not intelligence."""

import asyncio
import hashlib
import json
import math
import re
from collections.abc import AsyncGenerator

from app.ai.base import AgentTurn, AIError, T, Tool, ToolCall, ToolResult
from app.models import EMBEDDING_SIZE
from app.schemas import ChatMessage

COMMON_WORDS = set(
    "a an and are as at be by can do does for from how i in is it of on or our that the "
    "this to use was what when where which who why will with you your".split()
)


def words(text: str) -> list[str]:
    found = re.findall(r"[a-z0-9]+", text.lower())
    return [word.rstrip("s") for word in found if word not in COMMON_WORDS]


class MockProvider:
    name = "mock"
    model = "mock"

    def __init__(self, delay: float = 0.03):
        self.delay = delay

    async def stream(self, system: str, messages: list[ChatMessage]) -> AsyncGenerator[str]:
        question = messages[-1].content
        if "[[fail]]" in question:  # lets us show the error screen on purpose
            yield "This answer will stop "
            raise AIError("The mock provider failed on purpose.")
        try:
            data = json.loads(question)
        except ValueError:
            data = None
        if isinstance(data, dict) and data.get("notes"):
            note = data["notes"][0]
            body = [line for line in note["text"].splitlines() if line and line[0] != "#"]
            sentences = re.split(r"(?<=[.!?])\s", " ".join(body))
            wanted = set(words(data["question"]))
            best = max(sentences, key=lambda sentence: len(wanted & set(words(sentence))))
            answer = f"[Mock answer] Your notes say: {best} [{note['number']}]"
        else:
            answer = (
                f'[Mock answer] You asked: "{question[:200]}". This text comes from the mock '
                "provider, so no AI model was called. Set AI_PROVIDER in the .env file to get "
                "a real answer."
            )
        for part in re.findall(r"\S+\s*", answer):
            await asyncio.sleep(self.delay)
            yield part

    async def structured(self, system: str, user: str, schema: type[T]) -> T:
        data = json.loads(user)
        steps = ["Learn the idea", "Build a small example", "Explain it in your own words"]
        minutes = data["minutes_per_day"]
        return schema.model_validate(
            {
                "title": "[Mock] Study plan",
                "goal": data["goal"],
                "tasks": [
                    {"day": day, "title": steps[(day - 1) % len(steps)], "minutes": minutes}
                    for day in range(1, data["days"] + 1)
                ],
            }
        )

    def start_agent(self, system: str, user: str, tools: list[Tool]) -> "MockAgentSession":
        return MockAgentSession(user)


class MockAgentSession:
    """Always follows the same three steps: read the plan, propose one task, finish."""

    def __init__(self, user: str):
        self.request = user
        self.step = 0

    async def next(self, results: list[ToolResult]) -> AgentTurn:
        self.step += 1
        if self.step == 1:
            return AgentTurn("", [ToolCall("mock-1", "list_tasks", {})])
        if self.step == 2:
            task = {
                "day": 1,
                "title": f"Review: {self.request}"[:160],
                "minutes": 20,
                "reason": "[Mock] Chosen by a fixed rule, not by a model.",
            }
            return AgentTurn("", [ToolCall("mock-2", "propose_task", task)])
        return AgentTurn("[Mock answer] I proposed one task. Please approve or reject it.", [])


class MockEmbedder:
    """Compares shared words only. Real embeddings also understand meaning."""

    model = "mock-words"
    min_similarity = 0.1

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(text) for text in texts]

    def _one(self, text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_SIZE
        for word in set(words(text)):
            digest = hashlib.sha256(word.encode()).digest()
            vector[int.from_bytes(digest[:4], "big") % EMBEDDING_SIZE] = 1.0
        length = math.sqrt(sum(value * value for value in vector))
        if length == 0:
            vector[0] = 1.0
            return vector
        return [value / length for value in vector]
