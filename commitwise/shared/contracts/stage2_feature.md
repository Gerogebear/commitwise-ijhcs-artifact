# stage2 feature.json

`feature.json` 由 `capture.json` 提取而来，只保存窗口级特征，不保存任何主观标签。

## 顶层字段

- `participant_id`
- `session_id`
- `task_id`
- `feature_windows`

## feature_windows

固定 9 个窗口。每个窗口只保留：

| 字段 | 类型 | 说明 |
|---|---|---|
| `window_id` | `integer` | 窗口编号 |
| `window_state` | `string/null` | `WORK_ACTIVE / WORK_THINKING / REST_OFFTASK` |
| `features` | `object` | 15 维 Stage 1 对齐特征 |

## features 顺序

`PIM, PIS, PRM, HRM, HRS, DHR, DPR, IKM, HOM, BSR, BSM, PBS, DIK, DBS, DPB`
