# Architecture

```text
Angular (4400)  ->  FastAPI (8100)  ->  PostgreSQL + pgvector (5440)
                          |
                          ->  AI provider: mock, OpenAI or Claude
```

| Part | Place |
|---|---|
| Routes | `backend/app/routes/` |
| Provider contract | `backend/app/ai/base.py` |
| Providers | `backend/app/ai/*_provider.py` |
| Prompts | `backend/app/prompts.py` |
| Chunks, search, citations | `backend/app/notes.py` |
| Agent loop and tools | `backend/app/agent.py` |
| All browser requests | `frontend/src/app/core/api.ts` |
| Online demo without a server | `frontend/src/demo/` |

## Decisions

- **Streaming:** `POST` with server-sent events. After the first byte, an error travels as an `error` event.
- **Stop:** when the browser disconnects, `close_at_end` closes the stream to the provider.
- **Embeddings:** always mock or OpenAI, because Anthropic has no embedding model of its own.
- **Chat history:** the browser sends it. The server does not store it.
- **Agent:** the server sets the plan id. The model cannot choose it.
