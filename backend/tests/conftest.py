import json
import os

# Set before the app is imported. Tests never read .env values for these settings,
# never use your real database, and never call a paid API.
os.environ.update(
    AI_PROVIDER="mock",
    EMBEDDING_PROVIDER="mock",
    OPENAI_API_KEY="",
    ANTHROPIC_API_KEY="",
    DATABASE_URL=os.environ.get(
        "TEST_DATABASE_URL",
        "postgresql+psycopg://stackmentor:stackmentor@127.0.0.1:5440/stackmentor_test",
    ),
)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.ai.factory import get_provider
from app.ai.mock_provider import MockProvider
from app.db import engine
from app.main import app

assert engine.url.database.endswith("_test"), "Tests must use a test database"

PLAN = {
    "title": "Learn FastAPI",
    "goal": "Build a small API",
    "tasks": [
        {"day": 2, "title": "Add a database", "minutes": 40},
        {"day": 1, "title": "Write one route", "minutes": 30},
    ],
}


@pytest.fixture(scope="session")
def api():
    with TestClient(app) as client:
        yield client


@pytest.fixture
def client(api):
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE plans, notes RESTART IDENTITY CASCADE"))
    app.dependency_overrides[get_provider] = lambda: MockProvider(delay=0)
    yield api
    app.dependency_overrides.clear()


@pytest.fixture
def plan(client):
    return client.post("/api/plans", json=PLAN).json()


def use_provider(provider):
    app.dependency_overrides[get_provider] = lambda: provider


def read_events(response):
    """Turn an SSE body into a list of (name, data)."""
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    events = []
    for block in response.text.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line)
        if "event" in fields:
            events.append((fields["event"], json.loads(fields["data"])))
    return events
