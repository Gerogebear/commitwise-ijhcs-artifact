# Field Contract Overview

This directory is the source of truth for project data contracts. Dataset packets, Stage 1/Stage 2 scripts, and README documentation should follow these contracts.

## Stage 1

- [stage1_capture.md](/D:/fatigue_coding_experiment/shared/contracts/stage1_capture.md)
- [stage1_feature.md](/D:/fatigue_coding_experiment/shared/contracts/stage1_feature.md)
- [stage1_window_samples_csv.md](/D:/fatigue_coding_experiment/shared/contracts/stage1_window_samples_csv.md)
- [stage1_window_index_csv.md](/D:/fatigue_coding_experiment/shared/contracts/stage1_window_index_csv.md)
- [stage1_feature_abbreviations.md](/D:/fatigue_coding_experiment/shared/contracts/stage1_feature_abbreviations.md)

## Stage 2

- [stage2_capture.md](/D:/fatigue_coding_experiment/shared/contracts/stage2_capture.md)
- [stage2_feature.md](/D:/fatigue_coding_experiment/shared/contracts/stage2_feature.md)
- [stage2_window_model.md](/D:/fatigue_coding_experiment/shared/contracts/stage2_window_model.md)
- [stage2_rollup.md](/D:/fatigue_coding_experiment/shared/contracts/stage2_rollup.md)
- [stage2_llm_input.md](/D:/fatigue_coding_experiment/shared/contracts/stage2_llm_input.md)
- [stage2_llm_output.md](/D:/fatigue_coding_experiment/shared/contracts/stage2_llm_output.md)
- [stage2_post_commit_decision.md](/D:/fatigue_coding_experiment/shared/contracts/stage2_post_commit_decision.md)
- [stage2_evaluation.md](/D:/fatigue_coding_experiment/shared/contracts/stage2_evaluation.md)

## Shared Constraints

- `participant_id` uses the `Pxx` format.
- Stage 1 `capture.json` always has `stage: "stage1"` at the top level.
- Stage 2 `capture.json` always has `stage: "stage2"` and `session_context` at the top level.
- Stage 2 consumes the frozen Stage 1 model and feature order.
- Stage 2 `llm_output.json` keeps the `llm_inference` object.
- Stage 2 `post_commit_decision.json` stores the original LLM output, final confirmed labels, UI display status, and commit trailers.
- Stage 2 `evaluation.json` stores acceptance/edit status, final labels, and lightweight user ratings.
