# UI Directory

The `ui/` directory contains the interactive windows still used by the current project pipeline.

## Current UI Files

- `participant_session_form.py`
  - Stage 1 / Stage 2 startup information form
- `fatigue_popup.py`
  - Stage 1 fatigue score collection after each 5-minute formal window
- `post_commit_form.py`
  - Stage 2 post-commit support UI shown by the `commit-msg` hook for fatigue awareness or code quality warnings
  - Provides Need more evidence and Reject / Edit controls
- `session_end_form.py`
  - Stage 2 lightweight fit/helpfulness rating collection on a 1-7 scale
  - Records user acceptance/edit outcomes and final-label fit

## Recommended Entrypoints

### Stage 1

```powershell
python stage1/run_stage1_collection.py --realtime --use-ui --launch-vscode --force
```

### Stage 2

```powershell
python stage2/run_stage2_collection.py --realtime --use-ui --launch-vscode --force
python stage2/show_post_commit_decision.py --participant P01 --session S01
```
