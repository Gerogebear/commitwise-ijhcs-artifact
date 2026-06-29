# stage2 llm_output.json

`llm_output.json` 是 Stage 2 的原始 LLM 输出包。

## 顶层字段

只保留一个字段：
- `llm_inference`

## llm_inference

| 字段 | 类型 | 说明 |
|---|---|---|
| `fatigue_label` | `awake | mild | heavy` | LLM 的原始疲劳等级提议 |
| `code_risk` | `low | medium | high` | LLM 基于 `code_packet` 判断的代码风险标签 |
| `recommended_action` | `PASSIVE_STATUS_TAG | FATIGUE_AWARENESS | CODE_QUALITY_WARNING` | LLM 的原始动作提议 |
| `cot` | `string` | LLM 对三个标签的简短推理链 |
| `code_quality_suggestion` | `string` | `CODE_QUALITY_WARNING` 时给出一句具体代码质量修改建议；非 warning 时写 `No code-quality warning.` |

## 疲劳等级语义

- `awake`：清醒，对应 LLM 一位小数分数段 `1.0-3.0`
- `mild`：轻度疲劳，对应 LLM 一位小数分数段 `3.1-6.0`
- `heavy`：重度疲劳，对应 LLM 一位小数分数段 `6.1-9.0`
