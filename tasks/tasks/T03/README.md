# T03

T03 is a integration patch task focused on archived task id reuse.

## Goal

Wire the `TaskStore` id-state logic through to `validator` so archived ids do not block new active tasks.

## Focus files

- `src/task_store.cpp`
- `src/validator.cpp`
- `tests/visible/test_main.cpp`
- `tests/quick/test_main.cpp`

## Build

```powershell
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

## Task traits

- Requires clear active vs archived id semantics
- Not just a constant tweak, but a contract handoff fix
- The main focus is the store-validator integration boundary
