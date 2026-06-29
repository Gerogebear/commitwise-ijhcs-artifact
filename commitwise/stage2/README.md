# Stage 2: LLM-Driven Commit-Time UI

Stage 2 consumes the frozen Stage 1 fatigue model. It collects continuous coding data, predicts 5-minute fatigue scores, builds an LLM packet with fatigue evidence and code context, runs Gemma/Ollama inference, and then uses the LLM output to drive a post-commit support mechanism through a git `commit-msg` hook.

Evaluation records acceptance/edit behavior, the final three labels, and six optional 1-7 fit/helpfulness ratings.

## Main Pipeline

```text
run_stage2_collection.py
-> extract_stage2_features.py
-> predict_stage2_windows.py
-> build_stage2_prompt.py
-> run_gemma4_inference.py
-> run_post_commit_decision.py
-> show_stage2_popup.py
-> summarize_stage2_stats.py
-> plot_stage2_results.py
```

## Script Roles

- `run_stage2_collection.py`
  - prepares Stage 2 session files or runs the real-time Stage 2 collection flow
  - writes `capture.json` with `stage: "stage2"` and `session_context`
  - Stage 2 does not collect subjective ROF labels
  - when `--launch-vscode` is used, installs/updates the task repo `.git/hooks/commit-msg` hook and writes `.git/commitwise_stage2_context.json`
- `extract_stage2_features.py`
  - converts `capture.json` into `feature.json`
- `predict_stage2_windows.py`
  - loads the frozen Stage 1 model and writes `window_model.json`
- `build_stage2_prompt.py`
  - builds `rollup.json` and `llm_input.json`
  - includes scene context, fatigue score sequence, feature evidence, SHAP-style contribution summaries, and code focus blocks
- `run_gemma4_inference.py`
  - writes `llm_output.json`
  - returns `fatigue_label`, `code_risk`, `recommended_action`, `cot`, and `code_quality_suggestion`
  - formal runs use Gemma/Ollama
- `run_post_commit_decision.py`
  - called by the task repo `commit-msg` hook
  - runs or reads the LLM packet, applies the fixed action rule, opens the awareness/warning UI when needed, writes `post_commit_decision.json`, synchronizes `evaluation.json`, and appends `CommitWise-*` trailers to the real git commit message
- `show_post_commit_decision.py`
  - opens a saved post-commit decision for Need More Evidence review and manual record correction
- `show_stage2_popup.py`
  - read-only popup review helper that opens the current post-commit UI from existing `rollup.json` and `llm_output.json`
  - supports random sampling and action-filtered sampling without writing dataset files
- `run_stage2_ui.py`
  - evaluation helper for collecting fit/helpfulness ratings; the formal commit path is `run_post_commit_decision.py`
- `import_stage2_user_evaluation.py`
  - validates and imports the six 1-7 user rating fields plus UI-response fields into `evaluation.json`
- `summarize_stage2_stats.py`
  - writes concise Stage 2 usage/evaluation report tables under `artifacts/reports/`
- `plot_stage2_results.py`
  - writes the lightweight fit-score trend figure under `artifacts/plots/`

## Action Labels

- `PASSIVE_STATUS_TAG`: no interruption; attach the state to the commit record
- `FATIGUE_AWARENESS`: lightweight UI reminder about developer fatigue state
- `CODE_QUALITY_WARNING`: stronger UI warning for visible readability, maintainability, or quality-debt risk

## Popup Review

Use this helper when reviewing the Stage 2 UI without running a git commit or writing evaluation records:

```powershell
python stage2\show_stage2_popup.py --participant P05 --session S06
python stage2\show_stage2_popup.py --random
python stage2\show_stage2_popup.py --random --seed 42
python stage2\show_stage2_popup.py --random --action PASSIVE_STATUS_TAG
python stage2\show_stage2_popup.py --random --action FATIGUE_AWARENESS
python stage2\show_stage2_popup.py --random --action CODE_QUALITY_WARNING
```

The popup review command shows all three actions for inspection. The formal commit path keeps `PASSIVE_STATUS_TAG` silent and opens UI for `FATIGUE_AWARENESS` and `CODE_QUALITY_WARNING`.

## Formal Dataset Files

Each `datasets/stage2/participants/Pxx/sessions/Sxx/` directory keeps:

- `capture.json`
- `feature.json`
- `window_model.json`
- `rollup.json`
- `llm_input.json`
- `llm_output.json`
- `evaluation.json`

`post_commit_decision.json` is written by the commit-time path when a real commit is confirmed.
