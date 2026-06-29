# T06 Task Card

## Background

The overdue board started to include tasks that were already completed. It looks like a scheduler issue, but the active-view boundary in `TaskStore` is part of the problem too.

## Your task

1. Read `src/task_store.cpp` and `src/scheduler.cpp`
2. Confirm which tasks should count as active
3. Remove completed / archived leakage from overdue results
4. Run visible and quick tests for regression coverage

## Tips

- Check the task set before checking the order
- Completed and archived tasks should not remain in the work list
- Visible tests will check the result from an integration perspective
