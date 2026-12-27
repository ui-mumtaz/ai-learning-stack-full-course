import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from starlette.concurrency import run_in_threadpool

from app import prompts
from app.ai.base import AIError, AIProvider
from app.ai.factory import get_provider
from app.db import get_db
from app.models import Plan, Task
from app.schemas import PlanIn, PlanOut, PlanRequest, TaskDone, TaskOut

router = APIRouter(prefix="/api", tags=["plans"])
Db = Annotated[Session, Depends(get_db)]


def save_plan(db: Session, data: PlanIn) -> Plan:
    plan = Plan(
        title=data.title,
        goal=data.goal,
        tasks=[Task(**task.model_dump()) for task in data.tasks],
    )
    db.add(plan)
    db.commit()
    return plan


@router.get("/plans")
def list_plans(db: Db) -> list[PlanOut]:
    return db.scalars(
        select(Plan).options(selectinload(Plan.tasks)).order_by(Plan.id.desc()).limit(50)
    ).all()


@router.post("/plans", status_code=201)
def create_plan(data: PlanIn, db: Db) -> PlanOut:
    return save_plan(db, data)


@router.get("/plans/{plan_id}")
def read_plan(plan_id: int, db: Db) -> PlanOut:
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise HTTPException(404, "Plan not found.")
    return plan


@router.delete("/plans/{plan_id}", status_code=204)
def delete_plan(plan_id: int, db: Db) -> None:
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise HTTPException(404, "Plan not found.")
    db.delete(plan)
    db.commit()


@router.patch("/tasks/{task_id}")
def mark_task(task_id: int, data: TaskDone, db: Db) -> TaskOut:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(404, "Task not found.")
    task.done = data.done
    db.commit()
    return task


def check_plan(plan: PlanIn, request: PlanRequest) -> None:
    """The JSON shape is already valid. Here we check our own rules."""
    minutes: dict[int, int] = {}
    for task in plan.tasks:
        minutes[task.day] = minutes.get(task.day, 0) + task.minutes
    if max(minutes) > request.days:
        raise AIError("The model used more days than you asked for. Try again.")
    if max(minutes.values()) > request.minutes_per_day:
        raise AIError("The model planned too much work for one day. Try again.")


@router.post("/plans/generate", status_code=201)
async def generate_plan(
    request: PlanRequest, db: Db, provider: Annotated[AIProvider, Depends(get_provider)]
) -> PlanOut:
    draft = await provider.structured(prompts.PLAN, json.dumps(request.model_dump()), PlanIn)
    draft.goal = request.goal
    check_plan(draft, request)
    return await run_in_threadpool(lambda: PlanOut.model_validate(save_plan(db, draft)))
