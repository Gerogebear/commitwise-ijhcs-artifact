# Stage 1 `stage1_window_samples.csv` Contract

## Purpose

Combines all trainable windows into the XGBoost input table.

## Row Meaning

- One row = one trainable window.
- Includes only `WORK_ACTIVE` and `WORK_THINKING`.
- Excludes `REST_OFFTASK`.

## Column Order

```text
label_score,PIM,PIS,PRM,HRM,HRS,DHR,DPR,IKM,HOM,BSR,BSM,PBS,DIK,DBS,DPB
```

## Constraints

- `label_score` is a continuous number in `1.0..9.0`.
- Fatigue bands are `1.0-3.0 = awake`, `>3.0-6.0 = mild`, `>6.0-9.0 = heavy`.
- `null` feature values may remain in the CSV; XGBoost handles them through missing branches.
