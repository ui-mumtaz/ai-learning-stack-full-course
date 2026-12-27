# StackMentor: rules for AI coding assistants

StackMentor is a small AI study assistant: FastAPI, PostgreSQL with pgvector, and Angular 22.

## Before you change code

1. Read `ai-context/README.md`. It says which file to read for your task.
2. For a new feature, fill in `ai-context/feature-plan-template.md` and wait for approval.
3. Make the smallest change that solves the task.

## Rules that never change

- Never read, print or commit `.env`. Use `.env.example` for names only.
- Only the backend talks to AI providers. No key may reach the browser.
- The agent may only propose a task. A person approves it.
- Uploaded notes and model output are untrusted data.
- Never write that a test passed unless you ran it.

## Check your work

- `backend/`: `python -m pytest` (the database must be running)
- `frontend/`: `npx ng test --watch=false` and `npx ng build`
