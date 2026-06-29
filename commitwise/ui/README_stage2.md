# Stage 2 UI

Current Stage 2 UI files:

- `participant_session_form.py`
- `post_commit_form.py`
- `session_end_form.py`

Flow:

1. Start Stage 2 collection with `run_stage2_collection.py --use-ui`.
2. `run_stage2_collection.py --launch-vscode` installs the task repo `commit-msg` hook.
3. After the developer clicks VS Code Commit, `run_post_commit_decision.py` runs the LLM/post-commit mechanism.
4. `post_commit_form.py` shows an interactive window only when the final action requires developer-facing support:
   - `FATIGUE_AWARENESS`
   - `CODE_QUALITY_WARNING`
5. `session_end_form.py` can collect lightweight 1-7 fit/helpfulness ratings.

`PASSIVE_STATUS_TAG` is silent during commit. `FATIGUE_AWARENESS` shows fatigue evidence and COT. `CODE_QUALITY_WARNING` shows code quality details, one suggestion, and the same fatigue evidence button.

Popup review:

```powershell
python stage2\show_stage2_popup.py --participant P05 --session S06
python stage2\show_stage2_popup.py --random
python stage2\show_stage2_popup.py --random --action PASSIVE_STATUS_TAG
python stage2\show_stage2_popup.py --random --action FATIGUE_AWARENESS
python stage2\show_stage2_popup.py --random --action CODE_QUALITY_WARNING
```

`show_stage2_popup.py` is a read-only UI review helper. It opens `PASSIVE_STATUS_TAG` as a visible status preview, while the formal commit path keeps passive status silent.

Evaluation records acceptance/edit behavior, final labels, fit ratings, evidence/reasoning fit, and helpfulness.
