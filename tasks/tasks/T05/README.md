# T05

T05 is a refactoring task focused on duplicated summary logic in `cli.cpp` and `report.cpp`.

## Goal

Reduce duplicated summary rendering without changing the outward output structure.

## Focus files

- `src/report.cpp`
- `src/cli.cpp`
- `tests/visible/test_main.cpp`
- `tests/quick/test_main.cpp`

## Build

```powershell
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

## Task traits

- The repository already runs, but the structure contains duplication
- This is a refactoring task, not a feature task
- Visible and quick tests should remain stable before and after refactoring
