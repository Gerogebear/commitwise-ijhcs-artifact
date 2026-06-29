# T09

T09 is a refactoring task focused on readability of report and validator rules.

## Goal

Improve the readability of the high-priority reporting rule and the validation-layer rule expressions without changing behavior.

## Focus files

- `src/report.cpp`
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

- Behavior is already stable
- Best suited as a clean refactoring task
- The goal is clarity, not new behavior
