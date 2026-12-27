from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.ai.base import AIError
from app.config import get_settings
from app.db import create_tables, engine
from app.routes import agent, chat, notes, plans


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    create_tables()
    yield


app = FastAPI(title="StackMentor API", lifespan=lifespan)
app.include_router(plans.router)
app.include_router(chat.router)
app.include_router(notes.router)
app.include_router(agent.router)


@app.exception_handler(AIError)
def ai_error(_: Request, error: AIError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=502)


@app.exception_handler(OperationalError)
def database_error(_: Request, __: OperationalError) -> JSONResponse:
    return JSONResponse({"detail": "The database is not available."}, status_code=503)


@app.get("/api/health", tags=["health"])
def health() -> dict[str, str]:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    settings = get_settings()
    return {
        "status": "ok",
        "ai_provider": settings.ai_provider,
        "embedding_provider": settings.embedding_provider,
    }
