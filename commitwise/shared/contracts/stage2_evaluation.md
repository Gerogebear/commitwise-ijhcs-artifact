# stage2 evaluation.json

`evaluation.json` is the lightweight Stage 2 usage/evaluation record. It is synchronized from the final post-commit decision and optional user ratings.

## Top-Level Fields

- `participant_id`
- `session_id`
- `task_id`
- `final_fatigue_label`
- `final_code_risk`
- `final_action`
- `ui_mode`
- `shown_to_user`
- `accepted`
- `manual_edit`
- `rejected_fields`
- `fatigue_fit`
- `code_risk_fit`
- `action_fit`
- `evidence_fit`
- `reasoning_fit`
- `helpfulness`

## Ratings

The following fields are optional integer ratings on a `1-7` scale:

- `fatigue_fit`
- `code_risk_fit`
- `action_fit`
- `evidence_fit`
- `reasoning_fit`
- `helpfulness`

`accepted` is `true` when the confirmed labels were accepted without manual edits. `manual_edit` and `rejected_fields` record rejection/edit behavior for usage analysis.
