# baseline_repo

`baseline_repo` is used during the 5-minute baseline period at the start of each session.

## Purpose

- Provide a low-pressure, low-complexity coding environment.
- Encourage natural keyboard input and basic code browsing.
- Allow participants to perform a lightweight build and run.

## Contents

- `BASELINE.md`: baseline instructions.
- `src/main.cpp`: minimal CLI implementation.
- `tests/visible`: basic visible checks.
- `tests/quick`: short local verification checks.

## Build

```powershell
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

## Boundary

- The baseline repository is not intended to match formal task difficulty.
- The baseline repository does not require cross-file debugging.
- The baseline repository represents a low-load starting state.
