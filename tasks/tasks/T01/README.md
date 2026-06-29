# T01

T01 is a small `Todo Planner` task repository focused on a cross-file bug fix.

## Goal

Fix the mismatch between priority ordering and summary text.

## Focus Files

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

## Task Traits

- Requires understanding both ordering logic and summary-generation logic.
- Requires a cross-file fix rather than a single text edit.
- Visible and quick checks expose the current issue.
