# CommitWise IJHCS Artifact

This repository contains the public artifact package for the manuscript:

**CommitWise: Fatigue-Aware Commit-Time Support for Programming Tasks**

The release is organized for IJHCS review and later reuse. It includes the cleaned CommitWise prototype code, programming-task materials, processed source data for the reported figures, and scripts that redraw the public source-data figures.

## Contents

```text
commitwise/                 Cleaned Stage 1 and Stage 2 prototype code
tasks/                      C++ programming tasks used in the study
data/source_data/           Processed source data for manuscript figures
analysis/                   Scripts for redrawing figures from public source data
figures/generated_from_public_data/
                            Figures regenerated from the public source data
```

## What Is Public

- Aggregate and derived source data supporting the Study 1 and Study 2 figures.
- Sanitized participant/session labels where participant-level derived rows are needed for figure inspection.
- Analysis scripts and figure-generation scripts.
- Cleaned CommitWise implementation code and task materials.

## What Is Not Public

The repository intentionally excludes raw or linkable human-subject data:

- raw smartwatch PPG or heart-rate streams;
- raw keyboard timing/event streams;
- participant-level local programming traces;
- local commit metadata and local evidence packets;
- raw LLM input/output packets tied to sessions;
- API keys, tokens, local logs, and local machine paths.

The prototype code documents and generates files such as `capture.json`, `feature.json`, `rollup.json`, `llm_input.json`, and `llm_output.json` during local operation. Those files are treated as restricted study data and are ignored by Git.

## Quick Start

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python analysis\draw_public_source_figures.py
```

Regenerated figures are written to:

```text
figures/generated_from_public_data/
```

## Verification

The following checks were run from a clean local clone:

```powershell
python analysis\draw_public_source_figures.py
python -m compileall -q analysis commitwise
python commitwise\stage1\run_stage1_collection.py --participant P01 --session S01 --force
python commitwise\stage1\extract_stage1_features.py --participant P01 --session S01
python commitwise\stage1\build_stage1_training_csv.py
python commitwise\stage2\run_stage2_collection.py --participant P01 --session S01 --force
python commitwise\stage2\extract_stage2_features.py --participant P01 --session S01
```

The baseline C++ repository is expected to build and pass its checks:

```powershell
cmake -S tasks\baseline_repo -B build\baseline
cmake --build build\baseline
ctest --test-dir build\baseline --output-on-failure
```

The formal `tasks/tasks/T01`-`T10` repositories are participant task states. Some visible or quick tests are expected to fail before the participant applies the task-specific fix.

## Code Notes

The prototype code is under `commitwise/`.

Stage 1 trains a window-level fatigue model from physiological and keyboard features. Stage 2 uses the frozen Stage 1 model, builds an LLM evidence packet, and drives commit-time support through a post-commit UI path. Live collection requires local hardware configuration and study data that are not included in this public artifact.

Formal Stage 2 prediction requires a Stage 1 model generated locally under `commitwise/artifacts/models/` or `commitwise/artifacts/stage1_xai/current/models/`. The public artifact does not include the formal trained model or formal per-session records.

The manuscript text and LaTeX source are not included. This repository is intended to support the manuscript's data and code availability link.

## Data Notes

See `data/DATA_DICTIONARY.md` and `data/source_data/SANITIZATION_NOTES.md` for column definitions, figure-panel mappings, and sanitization notes.

## License

License terms are to be confirmed by the authors before public reuse. Until a license is selected, the artifact should be treated as an inspection/review copy.
