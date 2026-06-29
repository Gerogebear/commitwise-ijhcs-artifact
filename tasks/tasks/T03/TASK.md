# T03 Task Card

## Background

The system now allows archived task ids to be reused for new active tasks, but `TaskStore` and `validator` still do not implement that rule consistently.

## Your task

1. Read `src/task_store.cpp` and `src/validator.cpp`
2. Clarify the boundary between active ids and historical ids
3. Fix creation logic so archived ids can be reused
4. Keep duplicate active ids invalid

## Tips

- Do not remove all id checks
- Archived ids and active ids are not the same constraint layer
- Let the visible test make the rule explicit before you optimize the quick path
