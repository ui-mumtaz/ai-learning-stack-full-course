# Guardrails

1. **Understand first.** Read the file and its tests before you edit.
2. **Small changes.** Do not rename or reformat code that is not part of the task.
3. **No new package** without a reason in the plan.
4. **Validate at the edge.** Every request and every model result passes a Pydantic schema.
5. **Check business rules in code,** not only in a prompt.
6. **Safe errors.** Show a short message to the user. Write details to the log. Never show a raw provider error.
7. **Model names come from settings.** Do not write them in the code.
8. **Plain text only.** Never put model output in `innerHTML`.
9. **Stop and ask** before you delete data, change a table, or remove an approval step.
