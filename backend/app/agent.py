"""The agent loop. The model asks for tools. Our code decides what really happens."""

import json
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import func, select
from starlette.concurrency import run_in_threadpool

from app import prompts
from app.ai.base import AIProvider, Embedder, Tool, ToolCall, ToolResult
from app.config import get_settings
from app.db import SessionLocal
from app.models import Proposal, Task
from app.notes import find_sources
from app.schemas import Day, LongText, Minutes, ProposalOut, ShortText
from app.streaming import Events


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ListTasks(ToolInput):
    pass


class SearchNotes(ToolInput):
    query: LongText


class ProposeTask(ToolInput):
    day: Day
    title: ShortText
    minutes: Minutes
    reason: ShortText


INPUTS: dict[str, type[ToolInput]] = {
    "list_tasks": ListTasks,
    "search_notes": SearchNotes,
    "propose_task": ProposeTask,
}


def make_tool(name: str, description: str, **properties: Any) -> Tool:
    return Tool(
        name,
        description,
        {
            "type": "object",
            "properties": properties,
            "required": list(properties),
            "additionalProperties": False,
        },
    )


TOOLS = [
    make_tool("list_tasks", "Read all tasks in the current study plan."),
    make_tool(
        "search_notes",
        "Search the learner's uploaded notes.",
        query={"type": "string", "description": "What to look for"},
    ),
    make_tool(
        "propose_task",
        "Suggest one new task. It is saved only if the learner approves it.",
        day={"type": "integer", "description": "Day of the plan, from 1 to 60"},
        title={"type": "string", "description": "Starts with a verb, at most 160 characters"},
        minutes={"type": "integer", "description": "From 5 to 480"},
        reason={"type": "string", "description": "Why this task helps, at most 160 characters"},
    ),
]


class ToolProblem(Exception):
    """A tool error that the model may read and correct."""


class ToolBox:
    """Tools for one plan. The model never chooses the plan id."""

    def __init__(self, plan_id: int, embedder: Embedder):
        self.plan_id = plan_id
        self.embedder = embedder
        self.proposals: list[ProposalOut] = []

    async def run(self, call: ToolCall) -> ToolResult:
        try:
            input_type = INPUTS.get(call.name)
            if input_type is None:
                raise ToolProblem(f"There is no tool named {call.name}.")
            data = input_type.model_validate(call.arguments)
            if isinstance(data, SearchNotes):
                result = await self.search_notes(data)
            elif isinstance(data, ProposeTask):
                result = await run_in_threadpool(self.propose_task, data)
            else:
                result = await run_in_threadpool(self.list_tasks)
            return ToolResult(call.id, json.dumps(result))
        except ValidationError as error:
            fields = ", ".join(str(item["loc"][0]) for item in error.errors() if item["loc"])
            return ToolResult(call.id, f"Invalid values for: {fields}", is_error=True)
        except ToolProblem as error:
            return ToolResult(call.id, str(error), is_error=True)

    def list_tasks(self) -> list[dict[str, Any]]:
        with SessionLocal() as session:
            tasks = session.scalars(
                select(Task).where(Task.plan_id == self.plan_id).order_by(Task.day, Task.id)
            )
            return [
                {"day": t.day, "title": t.title, "minutes": t.minutes, "done": t.done}
                for t in tasks
            ]

    async def search_notes(self, data: SearchNotes) -> list[dict[str, Any]]:
        [vector] = await self.embedder.embed([data.query])
        sources = await run_in_threadpool(find_sources, vector, self.embedder)
        return [{"note": source.note_name, "text": source.text} for source in sources]

    def propose_task(self, data: ProposeTask) -> dict[str, Any]:
        limit = get_settings().agent_max_proposals
        if len(self.proposals) >= limit:
            raise ToolProblem(f"You can propose at most {limit} tasks in one run.")
        with SessionLocal() as session:
            same_title = func.lower(Proposal.title) == data.title.lower()
            waiting = session.scalar(
                select(Proposal.id).where(
                    Proposal.plan_id == self.plan_id, Proposal.status == "pending", same_title
                )
            )
            if waiting:
                raise ToolProblem("This task is already waiting for approval.")
            proposal = Proposal(plan_id=self.plan_id, **data.model_dump())
            session.add(proposal)
            session.commit()
            saved = ProposalOut.model_validate(proposal)
        self.proposals.append(saved)
        return {"status": "waiting for approval by the learner"}


async def run_agent(
    provider: AIProvider, embedder: Embedder, plan_id: int, request: str
) -> Events:
    toolbox = ToolBox(plan_id, embedder)
    session = provider.start_agent(prompts.AGENT, request, TOOLS)
    results: list[ToolResult] = []

    for step in range(1, get_settings().agent_max_steps + 1):
        turn = await session.next(results)
        if not turn.tool_calls:
            yield "done", {"text": turn.text, "stopped": False}
            return
        results = []
        for call in turn.tool_calls:
            before = len(toolbox.proposals)
            result = await toolbox.run(call)
            results.append(result)
            yield "step", {"step": step, "tool": call.name, "ok": not result.is_error}
            for proposal in toolbox.proposals[before:]:
                yield "proposal", proposal.model_dump()

    yield "done", {"text": "The agent reached its step limit and stopped.", "stopped": True}
