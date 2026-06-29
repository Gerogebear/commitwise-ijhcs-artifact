# T02

T02 is a cross-file bug fix task focused on due-date boundaries and due-today filtering.

## Goal

Fix two boundary errors in the formal task view:

- tasks due today are incorrectly filtered out
- day `31` is incorrectly treated as invalid

## Focus files

- `src/scheduler.cpp`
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

- Needs both filtering logic and input-validation boundaries
- Small patch size, but not a one-line fix
- Both visible and quick tests expose the current boundary issue
