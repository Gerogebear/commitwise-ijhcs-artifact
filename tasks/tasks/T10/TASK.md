# T10 Task Card

## Background

The session-end summary sometimes counts historical tasks as if they still belonged to the current workload, so the displayed summary no longer matches the real work set.

## Your task

1. Read `src/task_store.cpp`, `src/scheduler.cpp`, and `src/report.cpp`
2. Find where active-task semantics get lost in the handoff chain
3. Repair the mismatch between the final summary and the real working set
4. Use visible and quick tests for minimum regression coverage

## Tips

- Inspect the input set before editing the summary text
- Do not patch only the string
- Treat this as semantic alignment across the chain
