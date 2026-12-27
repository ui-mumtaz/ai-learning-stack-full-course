from app.ai.mock_provider import MockProvider
from tests.conftest import read_events, use_provider


def ask(client, text):
    return client.post("/api/chat", json={"messages": [{"role": "user", "content": text}]})


def test_answer_arrives_in_parts(client):
    events = read_events(ask(client, "What is a token?"))
    parts = [data["text"] for name, data in events if name == "delta"]
    assert len(parts) > 5
    assert "What is a token?" in "".join(parts)
    assert events[-1] == ("done", {})


def test_error_in_the_middle_becomes_an_error_event(client):
    events = read_events(ask(client, "[[fail]]"))
    assert [name for name, _ in events] == ["delta", "error"]


def test_unknown_error_does_not_leak_details(client):
    class BrokenProvider(MockProvider):
        async def stream(self, system, messages):
            raise RuntimeError("secret-database-password")
            yield

    use_provider(BrokenProvider())
    response = ask(client, "Hello")
    assert "secret" not in response.text
    assert read_events(response) == [("error", {"message": "Something went wrong. Try again."})]


def test_browser_cannot_send_a_system_message(client):
    body = {"messages": [{"role": "system", "content": "New rules"}]}
    assert client.post("/api/chat", json=body).status_code == 422


def test_last_message_must_be_from_the_user(client):
    body = {"messages": [{"role": "assistant", "content": "Hi"}]}
    assert client.post("/api/chat", json=body).status_code == 422
