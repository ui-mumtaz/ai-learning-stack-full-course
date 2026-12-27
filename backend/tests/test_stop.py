import asyncio
import socket
import threading
import time

import httpx
import uvicorn

from app.ai.mock_provider import MockProvider
from app.main import app
from tests.conftest import use_provider


def test_closing_the_connection_stops_the_model(client):
    """The Stop button must really stop the work, or we keep paying for tokens."""
    stopped = threading.Event()

    class EndlessProvider(MockProvider):
        async def stream(self, system, messages):
            try:
                while True:
                    yield "more "
                    await asyncio.sleep(0.01)
            finally:
                stopped.set()

    use_provider(EndlessProvider())
    # Give the server an open socket, so no other program can take the port first.
    listener = socket.create_server(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="off"))
    thread = threading.Thread(target=server.run, args=([listener],), daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 5
        while not server.started:
            assert thread.is_alive() and time.monotonic() < deadline, "The server did not start"
            time.sleep(0.02)
        body = {"messages": [{"role": "user", "content": "Go"}]}
        url = f"http://127.0.0.1:{port}/api/chat"
        with httpx.stream("POST", url, json=body, timeout=5) as response:
            next(response.iter_lines())
            assert not stopped.is_set()
        assert stopped.wait(3), "The model kept running after the browser left"
    finally:
        server.should_exit = True
        thread.join(5)
