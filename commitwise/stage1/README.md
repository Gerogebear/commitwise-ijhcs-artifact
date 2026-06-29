# Stage 1: Collection, Feature Extraction, XGBoost, and SHAP

Stage 1 is now the validated first-stage pipeline for this project. It turns one real-time coding session into window-level fatigue samples, trains an XGBoost regression model, and produces SHAP-based global explanations.

## Main Pipeline

```text
run_stage1_collection.py
-> check_stage1_capture_data.py
-> extract_stage1_features.py
-> build_stage1_training_csv.py
-> train_stage1_xgboost.py
-> run_stage1_modality_ablation.py
```

## Runtime Collection

Recommended real collection command:

```powershell
python stage1/run_stage1_collection.py --realtime --use-ui --launch-vscode --force
```

Current collection behavior:
- 5-minute baseline, followed by 9 formal 5-minute coding windows.
- Keyboard collection uses the `live` backend by default.
- Watch data is collected through the configured watch adapter. Hardware-specific ports, drivers, and SDK settings are configured in the local deployment environment.
- Each formal window ends with an English fatigue-score popup.
- `label_score` is a continuous number in `1.0..9.0`.
- Fatigue bands are `1.0-3.0 = awake`, `>3.0-6.0 = mild`, `>6.0-9.0 = heavy`.
- `--resume` can continue incomplete sessions from `capture.json`.

## Data Check And Feature Extraction

Run the read-only capture check before feature extraction:

```powershell
python stage1/check_stage1_capture_data.py
```

Check one session:

```powershell
python stage1/check_stage1_capture_data.py --participant P01 --session S01
```

Extract features:

```powershell
python stage1/extract_stage1_features.py
```

The feature extractor preserves floating-point `label_score`, computes the 15 Stage 1 features, keeps watch features for trainable windows, allows missing keyboard features for `WORK_THINKING`, and sets all features to `null` for `REST_OFFTASK`.

## Training Table, XGBoost, And SHAP

Build CSV/XLSX training tables:

```powershell
python stage1/build_stage1_training_csv.py
```

Train XGBoost and generate SHAP outputs:

```powershell
python stage1/train_stage1_xgboost.py
```

The final Stage 1 model uses low-score weighting while remaining a continuous regression model:

```powershell
python stage1/train_stage1_xgboost.py --freeze-preset ui_screenshot_v4 --sample-weight-mode low_smooth_3x
```

Run modality ablation:

```powershell
python stage1/run_stage1_modality_ablation.py
```

Run modality ablation for the final low-score weighted model:

```powershell
python stage1/run_stage1_modality_ablation.py --freeze-preset ui_screenshot_v4 --sample-weight-mode low_smooth_3x --run-dir artifacts/stage1_xai/current
```

Training-table behavior:
- Keeps only `WORK_ACTIVE` and `WORK_THINKING` windows with `eligible_for_fatigue_model = true`.
- Excludes `REST_OFFTASK`.
- Preserves floating-point `label_score`.
- Writes both sample tables and index tables.
- The XLSX analysis table includes `participant_id` so XGBoost can split by participant.

## Inputs And Outputs

Input:
- `datasets/stage1/participants/.../capture.json`

Intermediate outputs:
- `datasets/stage1/participants/.../feature.json`
- `artifacts/reports/stage1_window_samples.csv`
- `artifacts/reports/stage1_window_index.csv`
- `artifacts/reports/stage1_window_samples.xlsx`
- `artifacts/reports/stage1_window_index.xlsx`

Modeling outputs:
- `artifacts/stage1_xai/current/reports/stage1_xgboost_metrics.json`
- `artifacts/stage1_xai/current/reports/stage1_xgboost_predictions.csv`
- `artifacts/stage1_xai/current/reports/stage1_xgboost_shap_global.csv`
- `artifacts/stage1_xai/current/reports/stage1_modality_ablation.csv`
- `artifacts/stage1_xai/current/reports/stage1_modality_ablation.xlsx`
- `artifacts/stage1_xai/current/reports/stage1_modality_ablation.md`
- `artifacts/stage1_xai/current/reports/stage1_modality_ablation_by_participant.csv`
- `artifacts/stage1_xai/current/reports/stage1_modality_feature_sets.json`
- `artifacts/stage1_xai/current/models/stage1_xgboost_model_from_xai.json`
- `artifacts/stage1_xai/current/models/stage1_feature_order_from_xai.json`
- `artifacts/stage1_xai/current/figures/Fig1_Prediction_Residuals.png`
- `artifacts/stage1_xai/current/figures/Fig2_Global_Contribution.png`

## Status

Validated on April 25, 2026:
- Collection flow is connected end to end.
- Feature extraction logic is compatible with floating-point fatigue labels.
- Training-table assembly logic is compatible with floating-point fatigue labels.
- XGBoost, SHAP, and modality-ablation logic are ready for Stage 1 outputs.

Known boundary:
- Real watch hardware integration is not included in this repository.
