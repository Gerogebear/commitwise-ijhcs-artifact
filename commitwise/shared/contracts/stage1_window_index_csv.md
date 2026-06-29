# Stage 1 `stage1_window_index.csv` Contract

## Purpose

Stores the source identity for every row in `stage1_window_samples.csv`, so each training sample can be traced back to its participant, session, task, and window.

## Column Order

```text
participant_id,session_id,task_id,split,window_id,window_state,eligible_for_fatigue_model,label_score
```

## Constraints

- Row count must match `stage1_window_samples.csv`.
- Row order must match `stage1_window_samples.csv`.
- `label_score` is the same floating-point value used in the sample table.
- Only trainable windows should appear: `WORK_ACTIVE` and `WORK_THINKING` with `eligible_for_fatigue_model = true`.
