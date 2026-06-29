# Stage 1 `feature.json` Contract

## Purpose

Extracts window-level features from Stage 1 `capture.json` for training-table construction and XGBoost modeling.

## Top-Level Fields

| Field | Type | Description |
| --- | --- | --- |
| `participant_id` | `string` | Format: `Pxx` |
| `session_id` | `string` | `S01-S08` |
| `task_id` | `string` | `T01-T08` |
| `feature_windows` | `array[9]` | One-to-one mapping with `raw_windows` |

## Single `feature_windows[i]`

| Field | Type | Description |
| --- | --- | --- |
| `window_id` | `int` | Fixed range: `1..9` |
| `window_state` | `string/null` | `WORK_ACTIVE / WORK_THINKING / REST_OFFTASK` |
| `label_score` | `number/null` | Same value as the Stage 1 fatigue score in `1.0..9.0` |
| `features` | `object` | 15-dimensional feature object |

Fatigue score semantics:
- `1.0-3.0 = awake`
- `>3.0-6.0 = mild`
- `>6.0-9.0 = heavy`

## Feature Order

```text
[PIM, PIS, PRM, HRM, HRS, DHR, DPR, IKM, HOM, BSR, BSM, PBS, DIK, DBS, DPB]
```

## `features`

```json
{
  "PIM": null,
  "PIS": null,
  "PRM": null,
  "HRM": null,
  "HRS": null,
  "DHR": null,
  "DPR": null,
  "IKM": null,
  "HOM": null,
  "BSR": null,
  "BSM": null,
  "PBS": null,
  "DIK": null,
  "DBS": null,
  "DPB": null
}
```

## Constraints

- Keyboard features may be `null` for `WORK_THINKING`.
- `REST_OFFTASK` does not enter the training sample table.
- Feature abbreviations are defined in [stage1_feature_abbreviations.md](/D:/fatigue_coding_experiment/shared/contracts/stage1_feature_abbreviations.md).
