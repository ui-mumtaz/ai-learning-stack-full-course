from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent import run_agent
from app.ai.base import AIProvider, Embedder
from app.ai.factory import get_embedder, get_provider
from app.db import SessionLocal, get_db
from app.models import Plan, Proposal, Task
from app.schemas import AgentRequest, ProposalOut
from app.streaming import CloseAtEnd, safe_stream

router = APIRouter(prefix="/api", tags=["agent"])
Db = Annotated[Session, Depends(get_db)]


def existing_plan_id(request: AgentRequest) -> int:
    with SessionLocal() as session:
        if session.get(Plan, request.plan_id) is None:
            raise HTTPException(404, "Plan not found.")
    return request.plan_id


@router.post("/agent/run", response_class=EventSourceResponse)
async def agent_run(
    request: AgentRequest,
    plan_id: Annotated[int, Depends(existing_plan_id)],
    provider: Annotated[AIProvider, Depends(get_provider)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    cleanup: CloseAtEnd,
) -> AsyncIterator[ServerSentEvent]:
    events = run_agent(provider, embedder, plan_id, request.request)
    async for event in safe_stream(events, cleanup):
        yield event


@router.get("/plans/{plan_id}/proposals")
def pending_proposals(plan_id: int, db: Db) -> list[ProposalOut]:
    return db.scalars(
        select(Proposal)
        .where(Proposal.plan_id == plan_id, Proposal.status == "pending")
        .order_by(Proposal.id)
    ).all()


def lock_pending(db: Session, proposal_id: int) -> Proposal:
    # The row lock makes a double click safe: the second request waits, then sees the new status.
    proposal = db.scalar(select(Proposal).where(Proposal.id == proposal_id).with_for_update())
    if proposal is None:
        raise HTTPException(404, "Proposal not found.")
    if proposal.status != "pending":
        raise HTTPException(409, f"This proposal was already {proposal.status}.")
    return proposal


@router.post("/proposals/{proposal_id}/approve")
def approve(proposal_id: int, db: Db) -> ProposalOut:
    proposal = lock_pending(db, proposal_id)
    proposal.status = "approved"
    db.add(
        Task(
            plan_id=proposal.plan_id,
            day=proposal.day,
            title=proposal.title,
            minutes=proposal.minutes,
        )
    )
    db.commit()
    return proposal


@router.post("/proposals/{proposal_id}/reject")
def reject(proposal_id: int, db: Db) -> ProposalOut:
    proposal = lock_pending(db, proposal_id)
    proposal.status = "rejected"
    db.commit()
    return proposal
