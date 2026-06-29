# T06

T06 is a integration patch task focused on completed tasks leaking into the overdue view.

## Goal

Align `task_store.cpp` and `scheduler.cpp` on the active / completed / archived boundary so overdue results include only tasks that still require work.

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

- Requires both data-source and scheduling logic review
- The problem is not only ordering but also which tasks enter the ordering stage
- Visible tests behave like integration checks
