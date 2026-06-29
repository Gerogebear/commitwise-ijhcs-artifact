# T07

T07 is a test repair task focused on title-length rule drift.

## Goal

Confirm the current title rule in `validator.cpp` and repair `tests/visible` so it matches that rule.

## Focus files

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

- The core work is a test contract fix, not a complex algorithm
- You need to distinguish a changed rule from an assertion that needs updating
- Quick tests keep the minimum basic check for the current rule
