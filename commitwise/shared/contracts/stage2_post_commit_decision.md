# stage2 post_commit_decision.json

`post_commit_decision.json` records the final confirmed post-commit decision for one Stage 2 session.

## Top-Level Fields

| Field | Type | Description |
|---|---|---|
| `participant_id` | `string` | Participant id such as `P03` |
| `session_id` | `string` | Session id such as `S08` |
| `task_id` | `string` | Task id such as `T08` |
| `original_llm_inference` | `object` | Raw LLM labels and COT from `llm_output.json` |
| `final_fatigue_label` | `awake | mild | heavy` | Final confirmed fatigue label |
| `final_code_risk` | `low | medium | high` | Final confirmed code-risk label |
| `final_action` | `PASSIVE_STATUS_TAG | FATIGUE_AWARENESS | CODE_QUALITY_WARNING` | Final action after fixed rule recomputation |
| `ui_mode` | `PASSIVE_STATUS_TAG | FATIGUE_AWARENESS | CODE_QUALITY_WARNING` | UI mode selected before any manual correction |
| `shown_to_user` | `boolean` | Whether an awareness/warning window was shown during commit |
| `manual_edit` | `boolean` | Whether the user rejected or edited a label |
| `rejected_fields` | `array<string>` | Rejected/edited fields, usually `fatigue_label` and/or `code_risk` |
| `cot` | `string` | COT shown in the UI |
| `code_quality_suggestion` | `string` | One-sentence suggestion shown only for code-quality warnings |
| `fatigue_evidence` | `object` | Scene, score sequence, fatigue summary, and feature evidence |
| `commit_message_trailers` | `object` | Trailers appended to the git commit message |
| `commit_message_path` | `string/null` | Hook-provided commit message path, if available |
| `updated_git_commit_message` | `boolean` | Whether trailers were written to the commit message file |

## Fixed Action Rule

```text
medium/high code_risk -> CODE_QUALITY_WARNING
otherwise heavy fatigue -> FATIGUE_AWARENESS
otherwise -> PASSIVE_STATUS_TAG
```

## Commit Trailers

```text
CommitWise-Fatigue: heavy
CommitWise-Code-Risk: medium
CommitWise-Action: CODE_QUALITY_WARNING
CommitWise-Need-More-Evidence: P03/S08
```
