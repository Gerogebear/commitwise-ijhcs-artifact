# stage2 rollup.json

`rollup.json` 是送入 Prompt Builder 之前的 Stage 2 聚合包。

## 顶层字段

- `participant_id`
- `session_id`
- `task_id`
- `fatigue_packet`
- `context_packet`
- `code_packet`

## fatigue_packet

| 字段 | 类型 |
|---|---|
| `fatigue_score_seq` | `list[number]` |
| `fatigue_summary` | `string/null` |
| `top_feature_contrib` | `list[object]` |
| `feature_evidence_summary` | `list[string]` |

`fatigue_score_seq` in Stage 2 rollup is rounded to 1 decimal place for LLM readability. Each score represents one eligible 5-minute coding window, ordered from earlier to later; the final value is closest to commit time. One-decimal LLM score bands are `1.0-3.0 = awake`, `3.1-6.0 = mild`, and `6.1-9.0 = heavy`. `fatigue_summary` also states the final score band explicitly so the LLM does not reinterpret the scale from feature evidence.

`top_feature_contrib` 中每项保留：
- `feature`
- `meaning`
- `share_pct`
- `window_hits`
- `value`
- `baseline`
- `delta_pct`
- `evidence_sentence`

## context_packet

| 字段 | 类型 |
|---|---|
| `sleep_last_night_min` | `integer/null` |
| `work_place` | `string/null` |
| `work_clock` | `string/null` |
| `continuous_coding_min` | `integer/null` |
| `scene_semantics` | `object` |

`scene_semantics` 中保留：
- `work_clock_text`
- `work_place_text`
- `sleep_text`
- `continuous_coding_text`
- `scene_summary`

## code_packet

自动从真实任务仓库提取，包含：
- `commit_message`
- `diff_stats`
- `focus_blocks`

当前开发占位数据中的 `code_packet` 口径是：
- `before_code`：任务仓库当前片段，表示参试者提交前正在修改的代码
- `after_code`：按 `TASK.md` 指定任务目标推演出的最小修复后片段
- `diff_stats`：仅围绕 `TASK.md` 明确点名的文件统计，不再混入整个仓库的无关差异

`focus_blocks` 中尽量保留：
- `file_path`
- `block_name`
- `before_code`
- `after_code`
