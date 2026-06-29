from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
from typing import Any

THIS_DIR = Path(__file__).resolve().parent
ROOT_DIR = THIS_DIR.parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from stage2.common import (  # noqa: E402
    ELIGIBLE_STATES,
    KEYBOARD_FEATURES,
    STAGE1_FEATURE_ORDER,
    STAGE1_FEATURE_ORDER_PATH,
    STAGE1_MODEL_PATH,
    STAGE1_FEATURE_ORDER_FALLBACK_PATH,
    STAGE1_MODEL_FALLBACK_PATH,
    WATCH_FEATURES,
    build_window_model_template,
    ensure_dirs,
    feature_path,
    iter_schedule_sessions,
    load_stage1_feature_order,
    read_json,
    write_json,
    window_model_path,
)

try:
    import numpy as np
except ImportError as exc:  # pragma: no cover
    raise SystemExit("numpy is required for Stage 2 prediction. Please install it first.") from exc


def _load_model():
    try:
        import xgboost as xgb
    except ImportError as exc:  # pragma: no cover
        raise SystemExit("xgboost is required for Stage 2 prediction. Please install it first.") from exc

    model = xgb.XGBRegressor()
    model_path = STAGE1_MODEL_PATH if STAGE1_MODEL_PATH.exists() else STAGE1_MODEL_FALLBACK_PATH
    if not model_path.exists():
        raise SystemExit(f"Missing Stage 1 model: {STAGE1_MODEL_PATH}")
    model.load_model(model_path)
    return model


def _load_explainer(model):
    try:
        import shap
    except ImportError as exc:  # pragma: no cover
        raise SystemExit("shap is required for Stage 2 prediction. Please install it first.") from exc
    return shap.TreeExplainer(model)


def _modalities(feature_values: dict[str, Any]) -> list[str]:
    used = []
    if any(feature_values.get(name) is not None for name in WATCH_FEATURES):
        used.append("watch")
    if any(feature_values.get(name) is not None for name in KEYBOARD_FEATURES):
        used.append("keyboard")
    return used


def _vector(feature_values: dict[str, Any], feature_order: list[str]) -> list[float]:
    vector: list[float] = []
    for feature_name in feature_order:
        raw = feature_values.get(feature_name)
        vector.append(float(raw) if isinstance(raw, (int, float)) else float("nan"))
    return vector


def _top_shap_items(shap_row: np.ndarray, feature_order: list[str], feature_values: dict[str, Any], limit: int = 3) -> list[dict[str, float | str]]:
    ranked: list[tuple[str, float]] = []
    for feature_name, impact in zip(feature_order, shap_row.tolist()):
        if feature_values.get(feature_name) is None:
            continue
        ranked.append((feature_name, float(impact)))
    ranked.sort(key=lambda item: abs(item[1]), reverse=True)
    return [
        {
            "feature": feature_name,
            "impact": round(impact, 6),
        }
        for feature_name, impact in ranked[:limit]
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Predict Stage 2 window fatigue scores with the trained Stage 1 XGBoost model.")
    parser.add_argument("--participant", help="Optional participant id such as P01")
    parser.add_argument("--session", help="Optional session id such as S01")
    args = parser.parse_args()

    ensure_dirs()
    feature_order = load_stage1_feature_order()
    if feature_order != list(STAGE1_FEATURE_ORDER):
        source_path = STAGE1_FEATURE_ORDER_PATH if STAGE1_FEATURE_ORDER_PATH.exists() else STAGE1_FEATURE_ORDER_FALLBACK_PATH
        print(f"Using saved Stage 1 feature order from {source_path}")

    model = _load_model()
    explainer = _load_explainer(model)
    processed = 0

    for row, session_root in iter_schedule_sessions():
        participant_id = row["participant_id"]
        session_id = row["session_id"]
        task_id = row["task_id"]
        if args.participant and participant_id != args.participant:
            continue
        if args.session and session_id != args.session:
            continue

        feature_file = feature_path(participant_id, session_id)
        if not feature_file.exists():
            continue
        feature_payload = read_json(feature_file)
        output_payload = build_window_model_template(participant_id, session_id, task_id)

        for index, feature_window in enumerate(feature_payload.get("feature_windows", [])):
            model_window = output_payload["window_predictions"][index]
            feature_values = feature_window.get("features", {})
            window_state = feature_window.get("window_state")
            modalities = _modalities(feature_values)
            model_window["window_state"] = window_state
            model_window["used_modalities"] = modalities

            if window_state not in ELIGIBLE_STATES or not modalities:
                model_window["fatigue_score"] = None
                model_window["eligible_for_rollup"] = False if window_state is not None else None
                model_window["top_shap"] = []
                continue

            vector = _vector(feature_values, feature_order)
            if all(math.isnan(value) for value in vector):
                model_window["fatigue_score"] = None
                model_window["eligible_for_rollup"] = False
                model_window["top_shap"] = []
                continue

            matrix = np.asarray([vector], dtype=float)
            prediction = float(model.predict(matrix)[0])
            shap_values = explainer.shap_values(matrix)
            if isinstance(shap_values, list):
                shap_row = np.asarray(shap_values[0], dtype=float)[0]
            else:
                shap_row = np.asarray(shap_values, dtype=float)[0]

            model_window["fatigue_score"] = round(prediction, 6)
            model_window["eligible_for_rollup"] = True
            model_window["top_shap"] = _top_shap_items(shap_row, feature_order, feature_values)

        write_json(window_model_path(participant_id, session_id), output_payload)
        processed += 1

    print(f"Predicted Stage 2 window_model.json for {processed} session(s).")


if __name__ == "__main__":
    main()
