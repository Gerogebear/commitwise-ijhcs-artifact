# T01-T10 Task Catalog

This directory stores ten formal C++ task repositories. All tasks are built on the same small `Todo Planner` codebase, but each task has its own goal, focus files, and test entry points.

## Task summary

| task_id | type | theme | focus files |
| --- | --- | --- | --- |
| `T01` | bug fix | ordering summary mismatch | `scheduler.cpp`, `report.cpp` |
| `T02` | bug fix | due-date boundary and due-today filtering | `scheduler.cpp`, `validator.cpp` |
| `T03` | integration patch | archived id reuse rule not wired through | `task_store.cpp`, `validator.cpp` |
| `T04` | test repair | outdated visible test for report summary | `report.cpp`, `tests/visible` |
| `T05` | refactoring | duplicated summary logic in CLI and report | `report.cpp`, `cli.cpp` |
| `T06` | integration patch | overdue view leaks completed tasks | `task_store.cpp`, `scheduler.cpp` |
| `T07` | test repair | title-length rule changed but visible test did not | `validator.cpp`, `tests/visible` |
| `T08` | bug fix | active filtering and tie-breaking order are both wrong | `scheduler.cpp`, `task_store.cpp` |
| `T09` | refactoring | report limit-rule readability improvement | `report.cpp`, `validator.cpp` |
| `T10` | integration patch | store-scheduler-report handoff summary mismatch | `task_store.cpp`, `scheduler.cpp`, `report.cpp` |

## Stage coverage

- Stage 1: `T01-T08`
- Stage 2: `T01-T10`

## Task types

- `bug fix`: starts from a failing visible or quick check
- `integration patch`: focuses on cross-module contracts and handoff rules
- `test repair`: focuses on updating assertions, output contracts, or acceptance rules
- `refactoring`: focuses on structure cleanup while keeping behavior stable

## Files in each task repository

- `README.md`: organizer-facing summary
- `TASK.md`: participant-facing task card
- `tests/visible/`: checks participants can run directly
- `tests/quick/`: short checks for local verification
