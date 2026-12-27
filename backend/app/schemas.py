from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)
]
LongText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
]
Day = Annotated[int, Field(ge=1, le=60)]
Minutes = Annotated[int, Field(ge=5, le=480)]


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- study plans ---


class TaskIn(ApiModel):
    day: Day
    title: ShortText
    minutes: Minutes


class PlanIn(ApiModel):
    """Used for plans typed by a person and for plans written by a model."""

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    goal: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    tasks: Annotated[list[TaskIn], Field(min_length=1, max_length=60)]


class TaskOut(TaskIn):
    id: int
    done: bool


class PlanOut(ApiModel):
    id: int
    title: str
    goal: str
    created_at: datetime
    tasks: list[TaskOut]


class TaskDone(ApiModel):
    done: bool


class PlanRequest(ApiModel):
    goal: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]
    days: Annotated[int, Field(ge=1, le=14)] = 5
    minutes_per_day: Annotated[int, Field(ge=15, le=240)] = 45


# --- chat ---


class ChatMessage(ApiModel):
    # No "system" here: only our server writes the system prompt.
    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(min_length=1, max_length=20_000)]


class ChatRequest(ApiModel):
    messages: Annotated[list[ChatMessage], Field(min_length=1, max_length=20)]

    @model_validator(mode="after")
    def last_message_is_from_user(self) -> "ChatRequest":
        if self.messages[-1].role != "user":
            raise ValueError("The last message must come from the user.")
        return self


# --- notes ---


class NoteOut(ApiModel):
    id: int
    name: str
    created_at: datetime
    chunk_count: int


class AskRequest(ApiModel):
    question: LongText


class Source(ApiModel):
    number: int
    note_name: str
    text: str
    similarity: float


# --- agent ---


class AgentRequest(ApiModel):
    plan_id: int
    request: LongText


class ProposalOut(ApiModel):
    id: int
    plan_id: int
    day: int
    title: str
    minutes: int
    reason: str
    status: str
