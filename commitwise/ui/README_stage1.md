# Stage 1 UI Notes

This note covers the interactive windows currently used by Stage 1 real-time collection.

## 1. Participant/Session Form

File:
- [participant_session_form.py](/D:/fatigue_coding_experiment/ui/participant_session_form.py)

Purpose:
- Enter `participant_id`
- Enter `session_id`
- Display the matched `task_id`
- Display the matched `split`
- Continue to collection after validation succeeds

## 2. Fatigue Label Popup

File:
- [fatigue_popup.py](/D:/fatigue_coding_experiment/ui/fatigue_popup.py)

Purpose:
- Open after each 5-minute formal window
- Collect continuous `label_score` in `1.0..9.0`
- Use semantic bands: `1.0-3.0 = awake`, `>3.0-6.0 = mild`, `>6.0-9.0 = heavy`
- Return `window_id` and `label_score`

## 3. Stage Instruction Dialogs

File:
- [ui_dialogs.py](/D:/fatigue_coding_experiment/shared/ui_dialogs.py)

Purpose:
- Confirm instructions before baseline
- Confirm instructions before the formal task
- Show the completion message after collection

## 4. Real-Time Collection Entrypoint

Stage 1 real-time collection lives in:
- [stage1/run_stage1_collection.py](/D:/fatigue_coding_experiment/stage1/run_stage1_collection.py)

Recommended command:

```powershell
python stage1/run_stage1_collection.py --realtime --use-ui --launch-vscode --force
```
