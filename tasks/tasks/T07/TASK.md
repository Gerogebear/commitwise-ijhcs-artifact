# T07 Task Card

## Background

The title-validation rule was updated to allow short engineering abbreviations, but `tests/visible` still encodes the old expectation.

## Your task

1. Read `src/validator.cpp` and `tests/visible/test_main.cpp`
2. Confirm the current title-length rule
3. Repair the stale visible assertion
4. Keep quick tests aligned with the current rule

## Tips

- Decide whether the new rule is intentional before editing the test
- Do not revert the rule just to make the test green
- Treat this as contract repair, not new feature work
