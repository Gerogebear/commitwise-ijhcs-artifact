# stage2 window_model.json

`window_model.json` 是 Stage 2 对 Stage 1 窗口模型的消费结果。

## 顶层字段

- `participant_id`
- `session_id`
- `task_id`
- `window_predictions`

## window_predictions

每个窗口固定包含：

| 字段 | 类型 |
|---|---|
| `window_id` | `integer` |
| `start_min` | `string` |
| `end_min` | `string` |
| `window_state` | `string/null` |
| `used_modalities` | `list[string]` |
| `fatigue_score` | `number/null` |
| `eligible_for_rollup` | `boolean/null` |
| `top_shap` | `list[object]` |

`top_shap` 中每项包含：`feature`、`impact`
