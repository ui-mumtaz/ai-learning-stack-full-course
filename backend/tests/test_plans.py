import pytest

from app.ai.mock_provider import MockProvider
from tests.conftest import PLAN, use_provider


def test_health(client):
    assert client.get("/api/health").json() == {
        "status": "ok",
        "ai_provider": "mock",
        "embedding_provider": "mock",
    }


def test_create_and_read_plan_sorts_tasks_by_day(client):
    created = client.post("/api/plans", json=PLAN)
    assert created.status_code == 201
    plan = client.get(f"/api/plans/{created.json()['id']}").json()
    assert [task["day"] for task in plan["tasks"]] == [1, 2]
    assert client.get("/api/plans").json()[0]["id"] == plan["id"]


@pytest.mark.parametrize(
    "change",
    [
        {"title": "   "},
        {"tasks": []},
        {"tasks": [{"day": 0, "title": "x", "minutes": 30}]},
        {"tasks": [{"day": 1, "title": "x", "minutes": "many"}]},
    ],
)
def test_bad_plan_is_rejected(client, change):
    assert client.post("/api/plans", json=PLAN | change).status_code == 422
    assert client.get("/api/plans").json() == []


def test_missing_plan_and_task_give_404(client):
    assert client.get("/api/plans/999").status_code == 404
    assert client.delete("/api/plans/999").status_code == 404
    assert client.patch("/api/tasks/999", json={"done": True}).status_code == 404


def test_mark_task_done_and_delete_plan(client, plan):
    task = plan["tasks"][0]
    assert client.patch(f"/api/tasks/{task['id']}", json={"done": True}).json()["done"] is True
    assert client.delete(f"/api/plans/{plan['id']}").status_code == 204
    assert client.get(f"/api/plans/{plan['id']}").status_code == 404


def test_generated_plan_is_saved(client):
    body = {"goal": "Learn Angular signals", "days": 3, "minutes_per_day": 30}
    response = client.post("/api/plans/generate", json=body)
    assert response.status_code == 201
    assert response.json()["goal"] == "Learn Angular signals"
    assert len(response.json()["tasks"]) == 3
    assert len(client.get("/api/plans").json()) == 1


@pytest.mark.parametrize(
    ("task", "message"),
    [
        ({"day": 9, "title": "Too late", "minutes": 20}, "more days"),
        ({"day": 1, "title": "Too long", "minutes": 400}, "too much work"),
    ],
)
def test_plan_that_breaks_our_rules_is_not_saved(client, task, message):
    class BadProvider(MockProvider):
        async def structured(self, system, user, schema):
            return schema.model_validate({"title": "Bad", "goal": "Bad", "tasks": [task]})

    use_provider(BadProvider())
    response = client.post("/api/plans/generate", json={"goal": "Learn SQL", "days": 3})
    assert response.status_code == 502
    assert message in response.json()["detail"]
    assert client.get("/api/plans").json() == []
