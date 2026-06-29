# T04

T04 is a test repair task focused on report summary wording vs visible-test contract.

## Goal

Update assertions in `tests/visible` and confirm that the wording in `report.cpp` remains the canonical contract.

## Focus files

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

- Not a classic logic bug, but an output-contract drift
- The core work is deciding whether code behavior changed or the test contract needs updating
- Quick tests should stay lightweight and stable
