# CommitWise Prototype Code

This directory contains the cleaned prototype code used by the CommitWise study.

The code retains the original Stage 1 and Stage 2 pipeline structure:

- `stage1/`: collection templates, feature extraction, model training, SHAP analysis, and modality ablation.
- `stage2/`: Stage 2 collection templates, fatigue-score prediction, LLM-packet construction, inference helpers, commit-time UI support, and evaluation summaries.
- `shared/`: shared adapters, templates, UI helpers, and data-contract documentation.
- `configs/`: study schedule templates.
- `ui/`: desktop UI components.

The public artifact excludes formal per-session study packets. Files such as `capture.json`, `feature.json`, `window_model.json`, `rollup.json`, `llm_input.json`, `llm_output.json`, `evaluation.json`, and `post_commit_decision.json` are runtime outputs or restricted study records and should remain local.

Live collection also depends on local watch hardware configuration and is not expected to reproduce from this public package alone.
