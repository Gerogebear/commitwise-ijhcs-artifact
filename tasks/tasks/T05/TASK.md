# T05 Task Card

## Background

Both the CLI and report layers build summary output, which makes later changes easy to miss in one path.

## Your task

1. Read `src/report.cpp` and `src/cli.cpp`
2. Find the duplicated summary logic
3. Perform a small refactor while keeping the output unchanged
4. Run visible and quick tests to confirm behavior stability

## Tips

- Do not add new features
- Protect the output contract first
- Small extracted helpers are fine, large rewrites are not needed
