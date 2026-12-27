# Testing

| What | Command | Needs |
|---|---|---|
| Backend tests | `python -m pytest` in `backend/` | the database |
| Evaluation | `python -m evals.run` in `backend/` | the database, and a key if the provider is real |
| Frontend tests | `npx ng test --watch=false` in `frontend/` | nothing |

- Tests never call a paid API. Provider tests use the real SDKs with a fake server.
- A **test** checks our code and gives the same result every time. An **evaluation** checks the quality of answers and can change with the model.
- A pass with the mock provider says nothing about a real model.
- A new rule needs a test that fails without it.
