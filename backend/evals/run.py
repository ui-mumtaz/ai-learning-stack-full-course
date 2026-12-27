"""Ask a few fixed questions and check the answers.

Run from the backend folder:  python -m evals.run
It uses the provider from .env. With openai or claude, this costs a small amount of money.
It writes only to the test database.
"""

import json
import os
import sys
from pathlib import Path

os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://stackmentor:stackmentor@127.0.0.1:5440/stackmentor_test",
)

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import engine
from app.main import app

HERE = Path(__file__).parent
SAMPLES = HERE.parents[1] / "sample-notes"


def ask(client: TestClient, question: str) -> dict:
    response = client.post("/api/notes/ask", json={"question": question})
    lines = [line[6:] for line in response.text.splitlines() if line.startswith("data: ")]
    return json.loads(lines[-1])


def problems(case: dict, result: dict) -> list[str]:
    if "message" in result:
        return [f"error: {result['message']}"]
    answer = result["answer"].lower()
    names = [source["note_name"] for source in result["sources"]]
    if case["source"] is None:
        return ["cited a source for a question outside the notes"] if names else []
    found = []
    if case["source"] not in names:
        found.append(f"expected {case['source']}, got {names or 'no source'}")
    found += [f"missing word: {w}" for w in case.get("words", []) if w.lower() not in answer]
    found += [f"forbidden word: {w}" for w in case.get("forbidden", []) if w.lower() in answer]
    return found


def main() -> int:
    assert engine.url.database.endswith("_test")
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    passed = 0
    with TestClient(app) as client:
        with engine.begin() as connection:
            connection.execute(text("TRUNCATE plans, notes RESTART IDENTITY CASCADE"))
        for path in sorted(SAMPLES.glob("*.md")):
            client.post("/api/notes", files={"file": (path.name, path.read_bytes())})
        health = client.get("/api/health").json()
        print(f"AI: {health['ai_provider']}  Embeddings: {health['embedding_provider']}")
        for case in cases:
            wrong = problems(case, ask(client, case["question"]))
            passed += not wrong
            print("PASS" if not wrong else "FAIL", case["question"], *wrong, sep=" | ")
    print(f"{passed} of {len(cases)} passed")
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
