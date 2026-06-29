# T08

T08 is a cross-file bug fix task focused on active filtering plus tie-breaking order.

## Goal

Fix two issues that both affect the working list:

- completed tasks are incorrectly kept in the active view
- same-priority tasks are not ordered by earlier due date first

## Focus files

- `src/task_store.cpp`
- `src/scheduler.cpp`
- `tests/visible/test_main.cpp`
- `tests/quick/test_main.cpp`

## Build

```powershell
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

## Task traits

- Looks like a sorting problem, but task filtering is also wrong
- Needs both list membership and within-list ordering
- A typical cross-file bug-fix task
