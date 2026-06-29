# T02 Task Card

## Background

The current `Todo Planner` mishandles tasks due today and the month-end boundary, so filtering and validation no longer agree.

## Your task

1. Read `src/scheduler.cpp` and `src/validator.cpp`
2. Fix the missing due-today task in the working set
3. Fix the invalid handling of day `31`
4. Run `tests/visible` and `tests/quick` to confirm the boundary behavior is restored

## Tips

- Treat this as a boundary-condition fix, not a structural rewrite
- Filtering and validation should agree
- Do not treat today as already overdue
