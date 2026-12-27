# StackMentor: the AI Learning Stack full course project

An AI study assistant that uses every layer of the AI learning stack. It is the project of the full course on [AI Learning Stack](https://www.youtube.com/@AILearningStack).

**[Open the online demo](https://ui-mumtaz.github.io/ai-learning-stack-full-course/)**. The demo has no server and no AI model. Fixed rules in your browser write the answers, so it shows the pages and the steps, not the quality of the AI.

## What it does

- Answers questions in a streaming chat, with stop and retry
- Creates a study plan as checked JSON
- Answers from your own notes and shows the source
- Runs an agent that suggests tasks. A task is added only after you approve it

**Built with:** FastAPI, PostgreSQL with pgvector, OpenAI, a Claude adapter, Angular 22 and Docker Compose.

## Run it

You need Docker. You do not need an API key to begin.

```bash
git clone https://github.com/ui-mumtaz/ai-learning-stack-full-course.git
cd ai-learning-stack-full-course
docker compose up --build
```

Open http://localhost:4400. The API documentation is at http://localhost:8100/docs.

The app starts with the **mock** provider. Its answers are fixed rules and are marked `[Mock]`. You can upload the files in `sample-notes/` to try the notes page.

## Use a real model

1. Copy `.env.example` to `.env`. Write your key only in `.env`, because `.env.example` is public.
2. Set `AI_PROVIDER=openai` and `EMBEDDING_PROVIDER=openai`, and add your own `OPENAI_API_KEY`.
3. Run `docker compose up` again, and upload your notes again.

A real model costs money, so set a spending limit in your provider account. Never commit `.env`.

## Develop

```bash
docker compose up -d db

cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS and Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8100

cd frontend                       # in a second terminal
npm ci
npm start
```

You need Python 3.11 or newer, and Node.js 22.22.3, 24.15 or 26. Stop the `api` and `web` containers first, because they use the same ports.

| Check | Command |
|---|---|
| Backend tests | `python -m pytest` in `backend/` |
| Answers from notes | `python -m evals.run` in `backend/` |
| Token counts (needs an OpenAI key) | `python -m demos.tokens` in `backend/` |
| Frontend tests | `npx ng test --watch=false` in `frontend/` |

## What was really tested

| Part | Status |
|---|---|
| App with the mock provider, database, Docker | Run and tested |
| OpenAI and Claude adapters | Tested with the real SDKs and a fake server |
| Live OpenAI (`gpt-6-luna`, `text-embedding-3-small`) | Run on 27 December 2026: chat, study plan, agent, and 6 of 6 evaluation questions |
| Live Claude answers | **Not yet run** |

A small evaluation shows that the parts work together. It does not prove that every answer is right.

## Before you use this in production

This is a course project for your own computer. A real app also needs sign-in, a separate space for each user, rate and cost limits, HTTPS, strong database passwords, database migrations, backups and monitoring.

## Folders

| Path | What |
|---|---|
| `backend/` | API, AI providers, tests and evaluation |
| `frontend/` | Angular client, and the online demo in `src/demo/` |
| `ai-context/` | Project context for Copilot and Claude Code |
| `sample-notes/` | Notes to upload. One contains a harmless prompt injection |
| `db/` | First database setup |
