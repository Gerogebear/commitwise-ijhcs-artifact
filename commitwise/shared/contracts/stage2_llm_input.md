# stage2 llm_input.json

`llm_input.json` 是送给 Gemma 4 的正式 Prompt packet。该文件统一使用英文内容。

## 顶层字段

- `participant_id`
- `session_id`
- `role_contract`
- `task_definition`
- `decision_rubric`
- `fatigue_label_definition`
- `action_definition`
- `evidence_packet`
- `output_schema`

## evidence_packet

固定包含：
- `scene_summary`
- `fatigue_summary`
- `feature_evidence`
- `code_packet`

其中：
- `scene_summary` 为单段英文场景摘要文本
- `fatigue_summary` 为单段英文疲劳轨迹摘要文本；送入 LLM 的疲劳分数保留 1 位小数，每个分数代表 1 个 5-minute coding window，并显式说明 final score 所在档位
- `feature_evidence` 为英文证据句列表
- `code_packet` 保持结构化 JSON

Important fatigue rule:
- `fatigue_score_seq` is already computed from physiological and keyboard features.
- `fatigue_label` must be decided from the fatigue score sequence, especially the final score band.
- `feature_evidence` is explanation-only. It can explain why the score pattern is stable, rising, or falling, but it must not override the score band or infer another fatigue label.

## runtime prompt assembly

- `llm_input.json` keeps `scene_summary` inside `evidence_packet`
- at inference time, the runtime prompt lifts `scene_summary` into a dedicated scene block before the packet
- the packet sent to the LLM then keeps:
  - `fatigue_summary`
  - `feature_evidence`
  - `code_packet`

## output_schema

固定要求 LLM 返回：

```json
{
  "llm_inference": {
    "fatigue_label": "awake | mild | heavy",
    "code_risk": "low | medium | high",
    "recommended_action": "PASSIVE_STATUS_TAG | FATIGUE_AWARENESS | CODE_QUALITY_WARNING",
    "cot": "short reasoning chain grounded in the packet",
    "code_quality_suggestion": "one concise sentence for CODE_QUALITY_WARNING, otherwise No code-quality warning."
  }
}
```

## fatigue_label semantics

- `awake`: basically alert, one-decimal LLM score band `1.0-3.0`
- `mild`: fatigue has entered the workflow, one-decimal LLM score band `3.1-6.0`
- `heavy`: fatigue is clearly elevated, one-decimal LLM score band `6.1-9.0`
