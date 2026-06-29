from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

THIS_DIR = Path(__file__).resolve().parent
ROOT_DIR = THIS_DIR.parent
STAGE1_DIR = ROOT_DIR / "stage1"
if str(STAGE1_DIR) not in sys.path:
    sys.path.insert(0, str(STAGE1_DIR))

from stage1.feature_extraction import extract_keyboard_window_features, extract_watch_window_features

from stage2.common import STAGE1_FEATURE_ORDER


def extract_feature_payload(capture_payload: dict[str, Any]) -> dict[str, Any]:
    baseline = capture_payload.get("baseline", {})
    feature_windows = []

    for window in capture_payload.get("raw_windows", []):
        window_state = window.get("device_context", {}).get("window_state")
        watch_features = extract_watch_window_features(window, baseline)
        keyboard_features = extract_keyboard_window_features(
            window.get("keyboard", {}).get("events", []),
            baseline,
            window_state,
        )

        feature_values = {feature_name: None for feature_name in STAGE1_FEATURE_ORDER}
        feature_values.update(watch_features)
        feature_values.update(keyboard_features)

        if window_state == "REST_OFFTASK":
            feature_values = {feature_name: None for feature_name in STAGE1_FEATURE_ORDER}

        feature_windows.append(
            {
                "window_id": window.get("window_id"),
                "window_state": window_state,
                "features": feature_values,
            }
        )

    return {
        "participant_id": capture_payload.get("participant_id"),
        "session_id": capture_payload.get("session_id"),
        "task_id": capture_payload.get("task_id"),
        "feature_windows": feature_windows,
    }
