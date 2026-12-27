# Database

PostgreSQL 18 with pgvector 1.0. The tables are in `backend/app/models.py`.

| Table | Holds |
|---|---|
| `plans`, `tasks` | Approved study plans |
| `proposals` | Tasks the agent suggests: `pending`, `approved` or `rejected` |
| `notes`, `chunks` | Uploaded notes, their parts and their vectors |

- A vector has 1,536 numbers. Another size needs a table change.
- `chunks.embedding_model` stores which model made the vector. Never compare vectors from two models. After you change the embedding model, upload the notes again.
- Approving a proposal locks its row, so a double click adds one task.
- Tables are created when the API starts. A real app needs migrations, for example with Alembic.
- Tests use `stackmentor_test` and empty it. Never point them at another database.
