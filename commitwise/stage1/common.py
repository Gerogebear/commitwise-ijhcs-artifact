from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]


def _resolve_stage1_dataset_root() -> Path:
    candidates = [
        ROOT_DIR / "datasets" / "stage1" / "participants",
        ROOT_DIR / "datasets" / "stage1" / "participants" / "participants",
        ROOT_DIR / "datasets" / "stage1" / "stage1" / "participants",
    ]
    for candidate in candidates:
        if candidate.exists() and any(candidate.glob("P*/S*/capture.json")):
            return candidate
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


DATASET_ROOT = _resolve_stage1_dataset_root()
CONFIG_PATH = ROOT_DIR / "configs" / "stage1_schedule.csv"
ARTIFACT_REPORTS_DIR = ROOT_DIR / "artifacts" / "reports"
ARTIFACT_MODELS_DIR = ROOT_DIR / "artifacts" / "models"
BASELINE_DURATION_SEC = 300
FORMAL_WINDOW_DURATION_SEC = 300

FORMAL_WINDOW_TIMES = [
    (1, "0:00", "0:05"),
    (2, "0:05", "0:10"),
    (3, "0:10", "0:15"),
    (4, "0:15", "0:20"),
    (5, "0:20", "0:25"),
    (6, "0:25", "0:30"),
    (7, "0:30", "0:35"),
    (8, "0:35", "0:40"),
    (9, "0:40", "0:45"),
]

WINDOW_STATES = ("WORK_ACTIVE", "WORK_THINKING", "REST_OFFTASK")
ELIGIBLE_STATES = {"WORK_ACTIVE", "WORK_THINKING"}
STAGE1_FEATURE_ORDER = [
    "PIM",
    "PIS",
    "PRM",
    "HRM",
    "HRS",
    "DHR",
    "DPR",
    "IKM",
    "HOM",
    "BSR",
    "BSM",
    "PBS",
    "DIK",
    "DBS",
    "DPB",
]


def ensure_dirs() -> None:
    DATASET_ROOT.mkdir(parents=True, exist_ok=True)
    ARTIFACT_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACT_MODELS_DIR.mkdir(parents=True, exist_ok=True)


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_schedule_rows() -> list[dict[str, str]]:
    with CONFIG_PATH.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_schedule_map() -> dict[tuple[str, str], dict[str, str]]:
    return {(row["participant_id"], row["session_id"]): row for row in load_schedule_rows()}


def session_dir(participant_id: str, session_id: str) -> Path:
    return DATASET_ROOT / participant_id / session_id


def capture_path(participant_id: str, session_id: str) -> Path:
    return session_dir(participant_id, session_id) / "capture.json"


def feature_path(participant_id: str, session_id: str) -> Path:
    return session_dir(participant_id, session_id) / "feature.json"


def build_capture_template(participant_id: str, session_id: str, task_id: str) -> dict[str, Any]:
    return {
        "stage": "stage1",
        "participant_id": participant_id,
        "session_id": session_id,
        "task_id": task_id,
        "baseline": {
            "HRB": None,
            "PRB": None,
            "IKB": None,
            "BSB": None,
            "PBB": None,
        },
        "label_events": [
            {
                "window_id": window_id,
                "label_score": None,
            }
            for window_id, _, _ in FORMAL_WINDOW_TIMES
        ],
        "raw_windows": [
            {
                "window_id": window_id,
                "start_min": start_min,
                "end_min": end_min,
                "device_context": {
                    "foreground_app": None,
                    "window_state": None,
                    "eligible_for_fatigue_model": None,
                },
                "watch": {
                    "fs_hz": 60,
                    "ppg_raw": [],
                    "hr_bpm": [],
                },
                "keyboard": {
                    "event_count": 0,
                    "events": [],
                },
            }
            for window_id, start_min, end_min in FORMAL_WINDOW_TIMES
        ],
    }


def build_feature_template(participant_id: str, session_id: str, task_id: str) -> dict[str, Any]:
    return {
        "participant_id": participant_id,
        "session_id": session_id,
        "task_id": task_id,
        "feature_windows": [
            {
                "window_id": window_id,
                "window_state": None,
                "label_score": None,
                "features": {feature_name: None for feature_name in STAGE1_FEATURE_ORDER},
            }
            for window_id, _, _ in FORMAL_WINDOW_TIMES
        ],
    }


def iter_schedule_sessions() -> list[tuple[dict[str, str], Path, Path]]:
    sessions: list[tuple[dict[str, str], Path, Path]] = []
    for row in load_schedule_rows():
        participant_id = row["participant_id"]
        session_id = row["session_id"]
        sessions.append((row, capture_path(participant_id, session_id), feature_path(participant_id, session_id)))
    return sessions
