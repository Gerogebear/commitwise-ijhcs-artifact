from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_recall_fscore_support,
    r2_score,
)

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from common import STAGE1_FEATURE_ORDER  # noqa: E402
from train_stage1_xgboost import CONFIG as TRAIN_CONFIG  # noqa: E402
from train_stage1_xgboost import SAMPLE_WEIGHT_MODES  # noqa: E402
from train_stage1_xgboost import XGBoostXAIAnalyzer  # noqa: E402
from train_stage1_xgboost import map_score_to_tri_state  # noqa: E402

ROOT_DIR = THIS_DIR.parent
DEFAULT_DATA_FILE = ROOT_DIR / "artifacts" / "reports" / "stage1_window_samples.xlsx"
DEFAULT_RUN_DIR = ROOT_DIR / "artifacts" / "stage1_xai" / "current"
DEFAULT_REPORTS_DIR = DEFAULT_RUN_DIR / "reports"

WATCH_FEATURES = ["PIM", "PIS", "PRM", "HRM", "HRS", "DHR", "DPR"]
KEYBOARD_FEATURES = ["IKM", "HOM", "BSR", "BSM", "PBS", "DIK", "DBS", "DPB"]
FUSED_FEATURES = list(STAGE1_FEATURE_ORDER)

MODALITY_CONFIGS = [
    ("watch_only", WATCH_FEATURES, "Watch only"),
    ("keyboard_only", KEYBOARD_FEATURES, "Keyboard only"),
    ("watch_keyboard", FUSED_FEATURES, "Watch + keyboard"),
]

BEST_PARAM_KEYS = (
    "n_estimators",
    "max_depth",
    "learning_rate",
    "subsample",
    "colsample_bytree",
    "reg_alpha",
    "reg_lambda",
    "min_child_weight",
    "gamma",
    "dhr_feature_weight",
    "other_hr_feature_weight",
    "ppg_feature_weight",
    "keyboard_feature_weight",
)

TRI_LABELS = ["awake", "mild", "heavy"]


def _metric_bundle(y_true, y_pred) -> dict[str, float]:
    return {
        "r2": float(r2_score(y_true, y_pred)),
        "rmse": float(mean_squared_error(y_true, y_pred) ** 0.5),
        "mae": float(mean_absolute_error(y_true, y_pred)),
    }


def _tri_state_bundle(y_true, y_pred) -> dict[str, object]:
    y_true_tri = pd.Series(y_true).map(map_score_to_tri_state)
    y_pred_tri = pd.Series(y_pred).map(map_score_to_tri_state)
    prec, rec, f1, _ = precision_recall_fscore_support(
        y_true_tri,
        y_pred_tri,
        labels=TRI_LABELS,
        zero_division=0,
    )
    return {
        "accuracy": float(accuracy_score(y_true_tri, y_pred_tri)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true_tri, y_pred_tri)),
        "macro_f1": float(f1_score(y_true_tri, y_pred_tri, average="macro")),
        "confusion_matrix": confusion_matrix(y_true_tri, y_pred_tri, labels=TRI_LABELS).tolist(),
        "per_class": {
            label: {
                "precision": float(prec[idx]),
                "recall": float(rec[idx]),
                "f1": float(f1[idx]),
            }
            for idx, label in enumerate(TRI_LABELS)
        },
    }


def _prepare_analyzer(data_file: Path, freeze_preset: str | None, sample_weight_mode: str) -> XGBoostXAIAnalyzer:
    TRAIN_CONFIG["data_file"] = str(data_file)
    TRAIN_CONFIG["freeze_preset"] = freeze_preset
    TRAIN_CONFIG["sample_weight_mode"] = sample_weight_mode
    analyzer = XGBoostXAIAnalyzer()
    analyzer.prepare_data()
    return analyzer


def _best_params(analyzer: XGBoostXAIAnalyzer) -> dict[str, float | int]:
    if hasattr(analyzer, "best_search_result") and analyzer.best_search_result is not None:
        params = analyzer.best_search_result["params"]
        return {key: params[key] for key in BEST_PARAM_KEYS if key in params}
    params = analyzer.model.get_params()
    return {key: params[key] for key in BEST_PARAM_KEYS if key in params}


def _participant_metrics(analyzer: XGBoostXAIAnalyzer, modality_key: str, feature_names: list[str]) -> list[dict[str, object]]:
    X_test_subset = analyzer.X_test[feature_names].copy()
    participant_rows: list[dict[str, object]] = []
    for participant_id in analyzer.test_participants:
        mask = analyzer.participants.loc[analyzer.test_mask] == participant_id
        participant_X = X_test_subset.loc[mask].copy()
        participant_y = analyzer.y_test.loc[mask].copy()
        if participant_X.empty:
            continue
        participant_pred = analyzer.pipeline.predict(participant_X)
        metrics = _metric_bundle(participant_y, participant_pred)
        participant_rows.append(
            {
                "modality": modality_key,
                "participant_id": participant_id,
                "rows": int(len(participant_X)),
                "r2": metrics["r2"],
                "rmse": metrics["rmse"],
                "mae": metrics["mae"],
            }
        )
    return participant_rows


def _markdown_table(df: pd.DataFrame) -> str:
    display_df = df.copy()
    numeric_like = [
        column
        for column in display_df.columns
        if column not in {"modality", "display_name", "best_params_json"}
    ]
    for column in numeric_like:
        if pd.api.types.is_numeric_dtype(display_df[column]):
            display_df[column] = display_df[column].map(lambda value: f"{value:.4f}")
    headers = list(display_df.columns)
    rows = [[str(row[column]) for column in headers] for _, row in display_df.iterrows()]
    header_line = "| " + " | ".join(headers) + " |"
    separator_line = "| " + " | ".join(["---"] * len(headers)) + " |"
    body_lines = ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join([header_line, separator_line, *body_lines])


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 1 watch-only / keyboard-only / fused modality ablation.")
    parser.add_argument("--data-file", default=str(DEFAULT_DATA_FILE), help="Stage 1 analysis table (.xlsx).")
    parser.add_argument("--run-dir", default=str(DEFAULT_RUN_DIR), help="Stage 1 XAI run directory.")
    parser.add_argument(
        "--freeze-preset",
        default=None,
        help="Optional frozen preset name from train_stage1_xgboost.py.",
    )
    parser.add_argument(
        "--sample-weight-mode",
        default=TRAIN_CONFIG["sample_weight_mode"],
        choices=SAMPLE_WEIGHT_MODES,
        help="Optional continuous-regression sample weighting from train_stage1_xgboost.py.",
    )
    args = parser.parse_args()

    data_file = Path(args.data_file)
    run_dir = Path(args.run_dir)
    reports_dir = run_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    summary_rows: list[dict[str, object]] = []
    participant_rows: list[dict[str, object]] = []
    modality_feature_sets: dict[str, dict[str, object]] = {}

    for modality_key, feature_names, display_name in MODALITY_CONFIGS:
        print(f"Running Stage 1 ablation for {display_name}...")
        analyzer = _prepare_analyzer(data_file, args.freeze_preset, args.sample_weight_mode)
        analyzer.feature_names = feature_names

        X_train_subset = analyzer.X_train[feature_names].copy()
        X_test_subset = analyzer.X_test[feature_names].copy()
        analyzer.train_xgboost(X_train_subset, analyzer.y_train)

        train_pred = analyzer.pipeline.predict(X_train_subset)
        test_pred = analyzer.pipeline.predict(X_test_subset)
        train_metrics = _metric_bundle(analyzer.y_train, train_pred)
        test_metrics = _metric_bundle(analyzer.y_test, test_pred)
        train_tri = _tri_state_bundle(analyzer.y_train, train_pred)
        test_tri = _tri_state_bundle(analyzer.y_test, test_pred)
        params = _best_params(analyzer)

        summary_rows.append(
            {
                "modality": modality_key,
                "display_name": display_name,
                "feature_count": len(feature_names),
                "train_rows": int(len(X_train_subset)),
                "test_rows": int(len(X_test_subset)),
                "train_r2": train_metrics["r2"],
                "train_rmse": train_metrics["rmse"],
                "train_mae": train_metrics["mae"],
                "train_accuracy": train_tri["accuracy"],
                "train_balanced_accuracy": train_tri["balanced_accuracy"],
                "train_macro_f1": train_tri["macro_f1"],
                "train_awake_precision": train_tri["per_class"]["awake"]["precision"],
                "train_awake_recall": train_tri["per_class"]["awake"]["recall"],
                "train_awake_f1": train_tri["per_class"]["awake"]["f1"],
                "train_mild_precision": train_tri["per_class"]["mild"]["precision"],
                "train_mild_recall": train_tri["per_class"]["mild"]["recall"],
                "train_mild_f1": train_tri["per_class"]["mild"]["f1"],
                "train_heavy_precision": train_tri["per_class"]["heavy"]["precision"],
                "train_heavy_recall": train_tri["per_class"]["heavy"]["recall"],
                "train_heavy_f1": train_tri["per_class"]["heavy"]["f1"],
                "test_r2": test_metrics["r2"],
                "test_rmse": test_metrics["rmse"],
                "test_mae": test_metrics["mae"],
                "test_accuracy": test_tri["accuracy"],
                "test_balanced_accuracy": test_tri["balanced_accuracy"],
                "test_macro_f1": test_tri["macro_f1"],
                "test_awake_precision": test_tri["per_class"]["awake"]["precision"],
                "test_awake_recall": test_tri["per_class"]["awake"]["recall"],
                "test_awake_f1": test_tri["per_class"]["awake"]["f1"],
                "test_mild_precision": test_tri["per_class"]["mild"]["precision"],
                "test_mild_recall": test_tri["per_class"]["mild"]["recall"],
                "test_mild_f1": test_tri["per_class"]["mild"]["f1"],
                "test_heavy_precision": test_tri["per_class"]["heavy"]["precision"],
                "test_heavy_recall": test_tri["per_class"]["heavy"]["recall"],
                "test_heavy_f1": test_tri["per_class"]["heavy"]["f1"],
                "train_confusion_json": json.dumps(train_tri["confusion_matrix"], ensure_ascii=False),
                "test_confusion_json": json.dumps(test_tri["confusion_matrix"], ensure_ascii=False),
                "best_params_json": json.dumps(params, ensure_ascii=False, sort_keys=True),
            }
        )
        participant_rows.extend(_participant_metrics(analyzer, modality_key, feature_names))
        modality_feature_sets[modality_key] = {
            "display_name": display_name,
            "feature_count": len(feature_names),
            "feature_names": feature_names,
        }

    summary_df = pd.DataFrame(summary_rows)
    participant_df = pd.DataFrame(participant_rows)

    ordered_columns = [
        "modality",
        "display_name",
        "feature_count",
        "train_rows",
        "test_rows",
        "train_r2",
        "train_rmse",
        "train_mae",
        "train_accuracy",
        "train_balanced_accuracy",
        "train_macro_f1",
        "train_awake_precision",
        "train_awake_recall",
        "train_awake_f1",
        "train_mild_precision",
        "train_mild_recall",
        "train_mild_f1",
        "train_heavy_precision",
        "train_heavy_recall",
        "train_heavy_f1",
        "test_r2",
        "test_rmse",
        "test_mae",
        "test_accuracy",
        "test_balanced_accuracy",
        "test_macro_f1",
        "test_awake_precision",
        "test_awake_recall",
        "test_awake_f1",
        "test_mild_precision",
        "test_mild_recall",
        "test_mild_f1",
        "test_heavy_precision",
        "test_heavy_recall",
        "test_heavy_f1",
        "train_confusion_json",
        "test_confusion_json",
        "best_params_json",
    ]
    summary_df = summary_df[ordered_columns]

    summary_csv = reports_dir / "stage1_modality_ablation.csv"
    summary_xlsx = reports_dir / "stage1_modality_ablation.xlsx"
    summary_md = reports_dir / "stage1_modality_ablation.md"
    participant_csv = reports_dir / "stage1_modality_ablation_by_participant.csv"
    feature_sets_json = reports_dir / "stage1_modality_feature_sets.json"

    summary_df.to_csv(summary_csv, index=False, encoding="utf-8-sig")
    summary_df.to_excel(summary_xlsx, index=False)
    summary_md.write_text(
        "\n".join(
            [
                "# Stage 1 Modality Ablation",
                "",
                "This table compares held-out participant performance under three feature group settings:",
                "- `watch_only`: physiological watch features only",
                "- `keyboard_only`: keyboard behavior features only",
                "- `watch_keyboard`: all 15 Stage 1 features",
                f"- `freeze_preset`: `{args.freeze_preset}`" if args.freeze_preset else "- `freeze_preset`: `None (search mode)`",
                f"- `sample_weight_mode`: `{args.sample_weight_mode}`",
                "",
                _markdown_table(summary_df.drop(columns=["best_params_json", "train_confusion_json", "test_confusion_json"])),
                "",
                "## Best Parameters",
                "",
                *[
                    f"- `{row.modality}`: `{row.best_params_json}`"
                    for row in summary_df.itertuples(index=False)
                ],
                "",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    participant_df.to_csv(participant_csv, index=False, encoding="utf-8-sig")
    feature_sets_json.write_text(json.dumps(modality_feature_sets, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Wrote Stage 1 modality ablation summary to {summary_csv}")
    print(f"Wrote Stage 1 modality ablation Excel to {summary_xlsx}")
    print(f"Wrote Stage 1 modality ablation Markdown table to {summary_md}")
    print(f"Wrote participant-level held-out metrics to {participant_csv}")
    print(f"Wrote modality feature groups to {feature_sets_json}")


if __name__ == "__main__":
    main()
