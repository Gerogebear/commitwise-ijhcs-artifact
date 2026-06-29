# T10

T10 is a integration patch task focused on store-scheduler-report handoff summary.

## Goal

Fix the semantic mismatch in the store -> scheduler -> report handoff so the final summary describes the current active work set rather than the historical full set.

## Focus files

- `src/task_store.cpp`
- `src/scheduler.cpp`
- `src/report.cpp`
- `tests/visible/test_main.cpp`
- `tests/quick/test_main.cpp`

## Build

```powershell
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

## Task traits

- A typical chain-integration problem
- Each individual module may still look locally reasonable
- The key is deciding which stage should only see active tasks
