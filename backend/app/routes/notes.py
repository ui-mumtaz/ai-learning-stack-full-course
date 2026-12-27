import json
from collections.abc import AsyncIterator
from contextlib import aclosing
from pathlib import PurePath
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app import prompts
from app.ai.base import AIProvider, Embedder
from app.ai.factory import get_embedder, get_provider
from app.config import get_settings
from app.db import get_db
from app.models import Chunk, Note
from app.notes import check_citations, find_sources, split_into_chunks
from app.schemas import AskRequest, ChatMessage, NoteOut
from app.streaming import CloseAtEnd, Events, safe_stream

router = APIRouter(prefix="/api/notes", tags=["notes"])
Db = Annotated[Session, Depends(get_db)]
NOT_FOUND = "I could not find this in your notes."


@router.get("")
def list_notes(db: Db) -> list[NoteOut]:
    rows = db.execute(
        select(Note.id, Note.name, Note.created_at, func.count(Chunk.id).label("chunk_count"))
        .outerjoin(Chunk)
        .group_by(Note.id)
        .order_by(Note.id.desc())
    )
    return [NoteOut.model_validate(row) for row in rows]


@router.post("", status_code=201)
async def upload_note(
    file: UploadFile, db: Db, embedder: Annotated[Embedder, Depends(get_embedder)]
) -> NoteOut:
    limit = get_settings().max_note_bytes
    name = PurePath((file.filename or "").replace("\\", "/")).name[:160]
    if not name.lower().endswith((".txt", ".md")):
        raise HTTPException(415, "Please upload a .txt or .md file.")
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(413, f"The file is larger than {limit // 1000} KB.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise HTTPException(422, "The file is not UTF-8 text.") from error
    if "\x00" in text:
        raise HTTPException(422, "The file is not plain text.")
    chunks = split_into_chunks(text)
    if not chunks:
        raise HTTPException(422, "The file is empty.")

    vectors = await embedder.embed(chunks)
    note = Note(
        name=name,
        chunks=[
            Chunk(position=i, text=chunk, embedding=vector, embedding_model=embedder.model)
            for i, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True))
        ],
    )

    def save() -> NoteOut:
        db.add(note)
        db.commit()
        db.refresh(note)
        return NoteOut(
            id=note.id, name=note.name, created_at=note.created_at, chunk_count=len(chunks)
        )

    return await run_in_threadpool(save)


@router.delete("/{note_id}", status_code=204)
def delete_note(note_id: int, db: Db) -> None:
    note = db.get(Note, note_id)
    if note is None:
        raise HTTPException(404, "Note not found.")
    db.delete(note)
    db.commit()


async def answer_from_notes(
    provider: AIProvider, embedder: Embedder, question: str
) -> Events:
    [vector] = await embedder.embed([question])
    sources = await run_in_threadpool(find_sources, vector, embedder)
    if not sources:
        # No useful note, so we do not call the model at all.
        yield "done", {"answer": NOT_FOUND, "sources": [], "cited": False}
        return

    # JSON keeps the notes inside a data field, away from our instructions.
    prompt = json.dumps(
        {
            "question": question,
            "notes": [{"number": s.number, "text": s.text} for s in sources],
        }
    )
    answer = ""
    message = ChatMessage(role="user", content=prompt)
    async with aclosing(provider.stream(prompts.NOTES, [message])) as parts:
        async for text in parts:
            answer += text
            yield "delta", {"text": text}

    clean, used = check_citations(answer, sources)
    yield "done", {
        "answer": clean,
        "sources": [s.model_dump() for s in sources if s.number in used],
        "cited": bool(used),
    }


@router.post("/ask", response_class=EventSourceResponse)
async def ask_notes(
    request: AskRequest,
    provider: Annotated[AIProvider, Depends(get_provider)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    cleanup: CloseAtEnd,
) -> AsyncIterator[ServerSentEvent]:
    events = answer_from_notes(provider, embedder, request.question)
    async for event in safe_stream(events, cleanup):
        yield event
