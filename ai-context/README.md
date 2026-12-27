# Project context for AI coding assistants

These files help Copilot, Claude Code and new teammates understand the project before they change it.
They are not used by the AI inside the app.

| Your task | Read |
|---|---|
| Any change | [guardrails.md](guardrails.md) |
| New endpoint, page or AI feature | [architecture.md](architecture.md) |
| Tables or search | [database.md](database.md) |
| Tests or evaluation | [testing.md](testing.md) |
| A word is not clear | [glossary.md](glossary.md) |

**Workflow:** read, write a plan with [feature-plan-template.md](feature-plan-template.md), get approval, write code, test, update these files.

Keep every file short. When the code changes, change the matching file in the same commit. If a file and the code disagree, the code is right.
