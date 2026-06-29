# stage2 capture.json

`capture.json` 是 Stage 2 的原始采集包。它只保存原始 watch / keyboard 序列、session 上下文和 baseline，不包含主观 `ROF` 标签。

## 顶层字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `participant_id` | `string` | 参试者编号，如 `P01` |
| `session_id` | `string` | session 编号，如 `S01` |
| `task_id` | `string` | 任务编号，如 `T01` |
| `stage` | `string` | 固定为 `"stage2"` |
| `session_context` | `object` | 本次 Stage 2 session 的场景上下文 |
| `baseline` | `object` | baseline 特征基线 |
| `raw_windows` | `list[object]` | 9 个正式 5 分钟窗口 |

## session_context

| 字段 | 类型 | 说明 |
|---|---|---|
| `sleep_last_night_min` | `integer/null` | 前一晚睡眠时长，单位分钟 |
| `work_place` | `string/null` | 工作地点，例如 `lab`、`dorm` |
| `work_clock` | `string/null` | 本次 commit-time 发生的时刻，例如 `22:15` |

## baseline

沿用 Stage 1 的 baseline 标量：`HRB / PRB / IKB / BSB / PBB`

## raw_windows

固定 9 个窗口，每个窗口包含：
- `window_id`
- `start_min`
- `end_min`
- `device_context`
- `watch`
- `keyboard`

## device_context

| 字段 | 类型 |
|---|---|
| `foreground_app` | `string/null` |
| `window_state` | `WORK_ACTIVE | WORK_THINKING | REST_OFFTASK | null` |
| `eligible_for_fatigue_model` | `boolean/null` |
