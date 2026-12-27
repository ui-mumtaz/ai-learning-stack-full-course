from concurrent.futures import ThreadPoolExecutor

from app.ai.base import AgentTurn, ToolCall
from app.ai.mock_provider import MockProvider
from tests.conftest import read_events, use_provider


class ScriptedProvider(MockProvider):
    """Plays fixed agent turns and remembers the tool results it received."""

    def __init__(self, *turns, repeat=False):
        super().__init__(delay=0)
        self.turns = list(turns)
        self.repeat = repeat
        self.results = []

    def start_agent(self, system, user, tools):
        return self

    async def next(self, results):
        self.results += results
        return self.turns[0] if self.repeat else self.turns.pop(0)


def call(name, **arguments):
    return AgentTurn("", [ToolCall("call-1", name, arguments)])


def proposal(title="Write tests", **changes):
    values = {"day": 1, "title": title, "minutes": 20, "reason": "Practice"} | changes
    return call("propose_task", **values)


def run(client, plan):
    body = {"plan_id": plan["id"], "request": "Add practice"}
    return read_events(client.post("/api/agent/run", json=body))


def tasks(client, plan):
    return client.get(f"/api/plans/{plan['id']}").json()["tasks"]


def waiting(client, plan):
    return client.get(f"/api/plans/{plan['id']}/proposals").json()


def test_nothing_changes_before_approval(client, plan):
    events = run(client, plan)
    assert [name for name, _ in events] == ["step", "step", "proposal", "done"]
    assert len(tasks(client, plan)) == 2
    assert len(waiting(client, plan)) == 1


def test_approve_adds_the_task_once(client, plan):
    run(client, plan)
    url = f"/api/proposals/{waiting(client, plan)[0]['id']}/approve"
    assert client.post(url).json()["status"] == "approved"
    assert client.post(url).status_code == 409
    assert len(tasks(client, plan)) == 3
    assert waiting(client, plan) == []


def test_fast_double_click_adds_one_task(client, plan):
    run(client, plan)
    url = f"/api/proposals/{waiting(client, plan)[0]['id']}/approve"
    with ThreadPoolExecutor(5) as pool:
        codes = list(pool.map(lambda _: client.post(url).status_code, range(5)))
    assert sorted(codes) == [200, 409, 409, 409, 409]
    assert len(tasks(client, plan)) == 3


def test_reject_adds_nothing(client, plan):
    run(client, plan)
    number = waiting(client, plan)[0]["id"]
    assert client.post(f"/api/proposals/{number}/reject").json()["status"] == "rejected"
    assert client.post(f"/api/proposals/{number}/approve").status_code == 409
    assert len(tasks(client, plan)) == 2


def test_step_limit(client, plan):
    use_provider(ScriptedProvider(call("list_tasks"), repeat=True))
    events = run(client, plan)
    assert sum(name == "step" for name, _ in events) == 5
    assert events[-1][1]["stopped"] is True


def test_proposal_limit(client, plan):
    turns = [proposal(f"Task {n}") for n in range(4)]
    use_provider(ScriptedProvider(*turns, AgentTurn("Done", [])))
    run(client, plan)
    assert len(waiting(client, plan)) == 3


def test_model_cannot_approve_or_choose_another_plan(client, plan):
    provider = ScriptedProvider(
        call("approve_proposal", id=1), proposal(plan_id=999), AgentTurn("Done", [])
    )
    use_provider(provider)
    events = run(client, plan)
    assert [data["ok"] for name, data in events if name == "step"] == [False, False]
    assert all(result.is_error for result in provider.results)
    assert waiting(client, plan) == []


def test_bad_values_go_back_to_the_model(client, plan):
    provider = ScriptedProvider(proposal(minutes=9999), proposal(), AgentTurn("Done", []))
    use_provider(provider)
    run(client, plan)
    assert provider.results[0].content == "Invalid values for: minutes"
    assert len(waiting(client, plan)) == 1


def test_same_task_is_not_proposed_twice(client, plan):
    use_provider(ScriptedProvider(proposal(), proposal("WRITE TESTS"), AgentTurn("Done", [])))
    run(client, plan)
    assert len(waiting(client, plan)) == 1


def test_missing_plan(client):
    body = {"plan_id": 999, "request": "Hello"}
    assert client.post("/api/agent/run", json=body).status_code == 404
