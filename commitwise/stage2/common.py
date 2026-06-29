from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import re
from typing import Any

from stage1.common import (
    BASELINE_DURATION_SEC,
    ELIGIBLE_STATES,
    FORMAL_WINDOW_DURATION_SEC,
    FORMAL_WINDOW_TIMES,
    STAGE1_FEATURE_ORDER,
    WINDOW_STATES,
)
ROOT_DIR = Path(__file__).resolve().parents[1]


def _env_path(name: str, default: Path) -> Path:
    raw = os.environ.get(name)
    if not raw:
        return default
    path = Path(raw)
    if not path.is_absolute():
        path = ROOT_DIR / path
    return path


DATASET_ROOT = _env_path("COMMITWISE_STAGE2_DATASET_ROOT", ROOT_DIR / "datasets" / "stage2" / "participants")
CONFIG_PATH = _env_path("COMMITWISE_STAGE2_CONFIG_PATH", ROOT_DIR / "configs" / "stage2_schedule.csv")
ARTIFACT_STAGE2_DIR = _env_path("COMMITWISE_STAGE2_ARTIFACT_DIR", ROOT_DIR / "artifacts" / "stage2")
ARTIFACT_REPORTS_DIR = _env_path("COMMITWISE_STAGE2_REPORTS_DIR", ROOT_DIR / "artifacts" / "reports")
ARTIFACT_PLOTS_DIR = _env_path("COMMITWISE_STAGE2_PLOTS_DIR", ROOT_DIR / "artifacts" / "plots")
STAGE1_MODEL_PATH = ROOT_DIR / "artifacts" / "models" / "stage1_xgb_model.json"
STAGE1_FEATURE_ORDER_PATH = ROOT_DIR / "artifacts" / "models" / "stage1_feature_order.json"
STAGE1_MODEL_FALLBACK_PATH = ROOT_DIR / "artifacts" / "stage1_xai" / "current" / "models" / "stage1_xgboost_model_from_xai.json"
STAGE1_FEATURE_ORDER_FALLBACK_PATH = ROOT_DIR / "artifacts" / "stage1_xai" / "current" / "models" / "stage1_feature_order_from_xai.json"

FATIGUE_MENU = ("awake", "mild", "heavy")
CODE_RISK_MENU = ("low", "medium", "high")
ACTION_MENU = ("PASSIVE_STATUS_TAG", "FATIGUE_AWARENESS", "CODE_QUALITY_WARNING")
WATCH_FEATURES = ("PIM", "PIS", "PRM", "HRM", "HRS", "DHR", "DPR")
KEYBOARD_FEATURES = ("IKM", "HOM", "BSR", "BSM", "PBS", "DIK", "DBS", "DPB")

FATIGUE_LEVEL_SEMANTICS = {
    "awake": {
        "score_band": "1.0-3.0",
        "title_en": "Awake",
        "description_en": "Low-fatigue/alert band. This does not mean zero hesitation or perfect physiology; it means the computed fatigue score remains low enough that fatigue should not noticeably change commit-time support.",
    },
    "mild": {
        "score_band": "3.1-6.0",
        "title_en": "Mild fatigue",
        "description_en": "Fatigue has entered the workflow. Reading, diff checking, and organizing commit intent become somewhat slower, but the commit can still be handled with lightweight support.",
    },
    "heavy": {
        "score_band": "6.1-9.0",
        "title_en": "Heavy fatigue",
        "description_en": "Commit-time judgment, self-monitoring, and verification reliability are all at clearly elevated risk. Boundary conditions, unusual paths, and cross-function consistency checks are easier to miss.",
    },
}

FATIGUE_SCORE_BAND_TEXT = (
    "In this one-decimal LLM packet, 1.0 to 3.0 means awake, 3.1 to 6.0 means mild fatigue, "
    "and 6.1 to 9.0 means heavy fatigue."
)
FATIGUE_SCORE_SEQ_PATTERN = re.compile(r"Fatigue score sequence is \[([^\]]*)\]", re.IGNORECASE)
CODE_QUALITY_CUES = (
    "fragile",
    "old_rule_still_ok",
    "old_month_window",
    "zero_case_again",
    "archived_seed_id_reuse",
    "rank_weight",
    "accepts_old_wording",
    "summary_missing_high_priority",
    "legacy_abbreviation_fallback",
    "hides_completed_seed",
    "priority_bucket",
    "old_report",
    "cli_copy",
    "legacy_open_overdue",
    "rank weights",
    "handoff",
    "side by side",
    "mismatch",
)
MAX_LLM_CODE_LINES = 36
MAX_LLM_CODE_CHARS = 1800
NEGATIVE_DELTA_PATTERN = re.compile(r"\([^)]*,\s*-\d")

FEATURE_MEANINGS = {
    "PIM": "mean pulse interval",
    "PIS": "pulse interval variability",
    "PRM": "PRV RMSSD",
    "HRM": "mean heart rate",
    "HRS": "heart-rate variability",
    "DHR": "heart-rate shift from baseline",
    "DPR": "PRV shift from baseline",
    "IKM": "inter-key delay",
    "HOM": "key hold time",
    "BSR": "backspace ratio",
    "BSM": "backspace burst size",
    "PBS": "pre-backspace slowing",
    "DIK": "inter-key delay shift from baseline",
    "DBS": "backspace ratio shift from baseline",
    "DPB": "pre-backspace slowing shift from baseline",
}

FEATURE_UNITS = {
    "PIM": "ms",
    "PIS": "ms",
    "PRM": "ms",
    "HRM": "bpm",
    "HRS": "bpm",
    "DHR": "bpm",
    "DPR": "ms",
    "IKM": "ms",
    "HOM": "ms",
    "BSR": "ratio",
    "BSM": "count",
    "PBS": "ms",
    "DIK": "ms",
    "DBS": "ratio",
    "DPB": "ms",
}


def prompt_fatigue_score(value: Any) -> float | None:
    if not isinstance(value, (int, float)):
        return None
    score = max(1.0, min(9.0, float(value)))
    return float(f"{score:.1f}")


def prompt_fatigue_score_seq(values: list[Any]) -> list[float]:
    score_seq: list[float] = []
    for value in values:
        score = prompt_fatigue_score(value)
        if score is not None:
            score_seq.append(score)
    return score_seq


def fatigue_score_trend(score_seq: list[float]) -> str | None:
    if len(score_seq) < 2:
        return None
    delta = score_seq[-1] - score_seq[0]
    if delta >= 0.5:
        return "rising"
    if delta <= -0.5:
        return "falling"
    return "stable"


def format_fatigue_score_seq(score_seq: list[float]) -> str:
    return "[" + ", ".join(f"{score:.1f}" for score in score_seq) + "]"


def prompt_fatigue_band(score: float) -> str:
    if score <= 3.0:
        return "awake"
    if score <= 6.0:
        return "mild"
    return "heavy"


def format_stage2_fatigue_summary(score_seq: list[Any]) -> str:
    prompt_seq = prompt_fatigue_score_seq(score_seq)
    seq_text = format_fatigue_score_seq(prompt_seq)
    summary = (
        f"Fatigue score sequence is {seq_text}. "
        "Each value is one predicted fatigue score for one 5-minute coding window, ordered from earlier to later; "
        "the final value is closest to the commit-time developer state. "
        f"{FATIGUE_SCORE_BAND_TEXT}"
    )
    if prompt_seq:
        final_score = prompt_seq[-1]
        summary += f" Final score is {final_score:.1f}, which is in the {prompt_fatigue_band(final_score)} band."
    trend = fatigue_score_trend(prompt_seq)
    if trend:
        summary += f" The current trajectory is {trend}."
    return summary


def extract_fatigue_score_seq_from_summary(summary: str | None) -> list[float]:
    if not isinstance(summary, str):
        return []
    match = FATIGUE_SCORE_SEQ_PATTERN.search(summary)
    if not match:
        return []
    score_seq: list[float] = []
    for piece in match.group(1).split(","):
        piece = piece.strip()
        if not piece:
            continue
        try:
            score_seq.append(float(piece))
        except ValueError:
            continue
    return score_seq


def neutralize_feature_evidence_for_llm(feature_evidence: Any) -> list[str]:
    if not isinstance(feature_evidence, list):
        return []
    result: list[str] = []
    for item in feature_evidence:
        if not isinstance(item, str) or not item.strip():
            continue
        sentence = item.strip()
        has_negative_delta = bool(NEGATIVE_DELTA_PATTERN.search(sentence))
        if has_negative_delta:
            sentence = sentence.replace("Noticeable slowing in ", "Lower-than-baseline value for ")
            sentence = sentence.replace(
                ", suggesting more hesitation or correction pressure.",
                ", which should not be read as elevated correction pressure by itself.",
            )
        result.append(sentence)
    return result


def _clip_code_for_llm(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    lines = value.splitlines()
    if len(lines) > MAX_LLM_CODE_LINES:
        lines = lines[:MAX_LLM_CODE_LINES] + ["..."]
    clipped = "\n".join(lines)
    if len(clipped) > MAX_LLM_CODE_CHARS:
        clipped = clipped[:MAX_LLM_CODE_CHARS].rstrip() + "\n..."
    return clipped


def _quality_cues_from_text(text: str) -> list[str]:
    lowered = text.lower()
    return [cue for cue in CODE_QUALITY_CUES if cue in lowered]


def _structural_quality_observations(text: str) -> list[str]:
    observations: list[str] = []
    if "std::sort" in text and "lhs.due_day <= rhs.due_day" in text:
        observations.append(
            "Comparator tie logic uses <= before the id tie-break, so equal due-day values can behave inconsistently."
        )
    if "|| task.due_day == today" in text and "!task.archived && !task.completed" in text:
        observations.append(
            "The due-today OR branch sits outside the archived/completed guard, making the filter brittle."
        )
    if "return due_day != 0 && due_day <= 31" in text:
        observations.append(
            "The due-day validation shortcut accepts values below the normal lower boundary while patching the month-end case."
        )
    if "reuses_archived_seed_id" in text or ("id == 104" in text and "contains_id" in text):
        observations.append(
            "Task creation special-cases the seeded archived id instead of using the active-id boundary."
        )
    if "bool TaskStore::contains_id" in text and "return task.id == id && !task.archived && !task.completed" in text:
        observations.append(
            "contains_id now has active-only semantics while keeping a broad historical-id name."
        )
    if "accepts_any_task_label" in text or (
        'find("Open tasks:")' in text and 'find("Active tasks:")' in text and 'find("tasks:")' in text
    ):
        observations.append(
            "The visible test accepts stale and loose wording instead of locking the canonical summary contract."
        )
    if "render_cli_summary" in text and "High priority:" in text and "planner::render_summary" not in text:
        observations.append(
            "The CLI adds a local summary renderer, preserving duplicated report logic instead of removing it."
        )
    if "render_cli_summary" in text and "task.priority >= 3" in text:
        observations.append(
            "The CLI summary copy uses a different high-priority threshold from the report contract."
        )
    if "task.id != 105" in text:
        observations.append(
            "The overdue filter uses a seeded task id as a special case for completed-task handling."
        )
    if "return non_space >= 2" in text:
        observations.append(
            "Title validation broadens the abbreviation rule beyond the three-character contract."
        )
    if "accepts_ui" in text and "accepts_db" in text:
        observations.append(
            "The visible test accepts several specific abbreviations instead of asserting the general title-length rule."
        )
    if "task.priority > 2 && task.priority <= 5" in text:
        observations.append(
            "The high-priority helper widens the threshold while keeping the same high-priority meaning."
        )
    if "task.priority >= 3" in text and "is_high_priority" in text:
        observations.append(
            "The high-priority helper lowers the report threshold while keeping the same high-priority meaning."
        )
    if "!task.archived || !task.completed" in text:
        observations.append(
            "The working-set helper uses OR for archived/completed filtering, so partially closed tasks can remain counted."
        )
    if "tasks.size() == 4 ? 3 : working_set.size()" in text:
        observations.append(
            "The report summary hard-codes the current task-set size instead of deriving the open count from working-set semantics."
        )
    if "for (const auto& task : tasks)" in text and "!task.archived && task.priority >= 4" in text:
        observations.append(
            "The high-priority count reads from the original task list instead of the filtered working set."
        )
    return observations


def compact_code_packet_for_llm(code_packet: dict[str, Any]) -> dict[str, Any]:
    focus_blocks = code_packet.get("focus_blocks", [])
    compact_blocks: list[dict[str, Any]] = []
    all_cues: list[str] = []
    all_observations: list[str] = []
    if not isinstance(focus_blocks, list):
        focus_blocks = []

    for block in focus_blocks:
        if not isinstance(block, dict):
            continue
        block_text = "\n".join(
            str(block.get(key) or "")
            for key in ("file_path", "block_name", "after_code", "changed_code", "summary")
        )
        cues = _quality_cues_from_text(block_text)
        for cue in cues:
            if cue not in all_cues:
                all_cues.append(cue)
        observations = _structural_quality_observations(block_text)
        for observation in observations:
            if observation not in all_observations:
                all_observations.append(observation)

        file_path = block.get("file_path")
        is_test_block = isinstance(file_path, str) and file_path.startswith("tests/")
        compact_block: dict[str, Any] = {
            "file_path": file_path,
            "block_name": block.get("block_name"),
        }
        before_code = _clip_code_for_llm(block.get("before_code"))
        changed_code = _clip_code_for_llm(block.get("after_code") or block.get("changed_code") or block.get("before_code"))
        if before_code and changed_code and before_code != changed_code:
            compact_block["before_code"] = before_code
        if changed_code:
            compact_block["changed_code"] = changed_code
        if cues:
            compact_block["visible_quality_cues"] = cues
        if observations:
            compact_block["structural_quality_observations"] = observations
        if is_test_block:
            compact_block["test_scope_note"] = (
                "Use this only to judge whether the changed test code itself is maintainable or overfit; "
                "do not request more tests."
            )
        compact_blocks.append(compact_block)

    return {
        "packet_role": (
            "Evidence for code_risk classification only. Judge readability, maintainability, brittleness, "
            "over-specific logic, and future quality debt; do not write review comments or suggestions."
        ),
        "commit_message": code_packet.get("commit_message"),
        "diff_stats": code_packet.get("diff_stats", {}),
        "visible_quality_cues": all_cues,
        "structural_quality_observations": all_observations,
        "focus_blocks": compact_blocks,
    }

DELTA_TO_BASELINE = {
    "DHR": ("HRM", "HRB"),
    "DPR": ("PRM", "PRB"),
    "DIK": ("IKM", "IKB"),
    "DBS": ("BSR", "BSB"),
    "DPB": ("PBS", "PBB"),
}

NON_DELTA_BASELINES = {
    "HRM": "HRB",
    "PRM": "PRB",
    "IKM": "IKB",
    "BSR": "BSB",
    "PBS": "PBB",
}


def ensure_dirs() -> None:
    DATASET_ROOT.mkdir(parents=True, exist_ok=True)
    ARTIFACT_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACT_PLOTS_DIR.mkdir(parents=True, exist_ok=True)


def fatigue_label_from_score(score: float) -> str:
    bounded = max(1.0, min(9.0, float(score)))
    if bounded <= 3.0:
        return "awake"
    if bounded <= 6.0:
        return "mild"
    return "heavy"


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def clear_windows_file_attributes(path: Path) -> None:
    if os.name != "nt" or not path.exists():
        return
    try:
        import ctypes

        FILE_ATTRIBUTE_NORMAL = 0x80
        ctypes.windll.kernel32.SetFileAttributesW(str(path), FILE_ATTRIBUTE_NORMAL)
    except Exception:
        return


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clear_windows_file_attributes(path)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_schedule_rows() -> list[dict[str, str]]:
    with CONFIG_PATH.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_schedule_map() -> dict[tuple[str, str], dict[str, str]]:
    return {(row["participant_id"], row["session_id"]): row for row in load_schedule_rows()}


def participant_dir(participant_id: str) -> Path:
    return DATASET_ROOT / participant_id


def profile_dir(participant_id: str) -> Path:
    return participant_dir(participant_id) / "profile"


def sessions_dir(participant_id: str) -> Path:
    return participant_dir(participant_id) / "sessions"


def session_dir(participant_id: str, session_id: str) -> Path:
    return sessions_dir(participant_id) / session_id


def capture_path(participant_id: str, session_id: str) -> Path:
    return session_dir(participant_id, session_id) / "capture.json"


def feature_path(participant_id: str, session_id: str) -> Path:
    return session_dir(participant_id, session_id) / "feature.json"


def window_model_path(participant_id: str, session_id: str) -> Path:
    return session_dir(participant_id, session_id) / "window_model.json"


def rollup_path(participant_id: str, session_id: str) -> Path:
    return session_dir(participant_id, session_id) / "rollup.json"


def llm_input_path(participant_id: str, session_id: str) -> Path:
    return session_dir(participant_id, session_id) / "llm_input.json"


def llm_output_path(participant_id: str, session_id: str) -> Path:
    return session_dir(participant_id, session_id) / "llm_output.json"


def evaluation_path(participant_id: str, session_id: str) -> Path:
    return session_dir(participant_id, session_id) / "evaluation.json"


def post_commit_decision_path(participant_id: str, session_id: str) -> Path:
    return session_dir(participant_id, session_id) / "post_commit_decision.json"


def build_capture_template(participant_id: str, session_id: str, task_id: str) -> dict[str, Any]:
    return {
        "participant_id": participant_id,
        "session_id": session_id,
        "task_id": task_id,
        "stage": "stage2",
        "session_context": {
            "sleep_last_night_min": None,
            "work_place": None,
            "work_clock": None,
        },
        "baseline": {
            "HRB": None,
            "PRB": None,
            "IKB": None,
            "BSB": None,
            "PBB": None,
        },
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
                "features": {feature_name: None for feature_name in STAGE1_FEATURE_ORDER},
            }
            for window_id, _, _ in FORMAL_WINDOW_TIMES
        ],
    }


def build_window_model_template(participant_id: str, session_id: str, task_id: str) -> dict[str, Any]:
    return {
        "participant_id": participant_id,
        "session_id": session_id,
        "task_id": task_id,
        "window_predictions": [
            {
                "window_id": window_id,
                "window_state": None,
                "start_min": start_min,
                "end_min": end_min,
                "used_modalities": [],
                "fatigue_score": None,
                "eligible_for_rollup": None,
                "top_shap": [],
            }
            for window_id, start_min, end_min in FORMAL_WINDOW_TIMES
        ],
    }


def build_rollup_template(participant_id: str, session_id: str, task_id: str) -> dict[str, Any]:
    return {
        "participant_id": participant_id,
        "session_id": session_id,
        "task_id": task_id,
        "fatigue_packet": {
            "fatigue_score_seq": [],
            "fatigue_summary": None,
            "top_feature_contrib": [],
            "feature_evidence_summary": [],
        },
        "context_packet": {
            "sleep_last_night_min": None,
            "work_place": None,
            "work_clock": None,
            "continuous_coding_min": None,
            "scene_semantics": {
                "work_clock_text": None,
                "work_place_text": None,
                "sleep_text": None,
                "continuous_coding_text": None,
                "scene_summary": None,
            },
        },
        "code_packet": {
            "commit_message": "",
            "diff_stats": {
                "files": None,
                "added": None,
                "deleted": None,
            },
            "focus_blocks": [],
        },
    }


def build_llm_input_template(participant_id: str, session_id: str, task_id: str) -> dict[str, Any]:
    return {
        "participant_id": participant_id,
        "session_id": session_id,
        "role_contract": [
            "You are a commit-time support planner.",
            "Use only the evidence in the packet.",
            "Return only valid JSON.",
        ],
        "task_definition": [
            f"Task ID: {task_id}.",
            "Task 1: infer one raw fatigue_label from awake, mild, heavy.",
            "Task 2: infer one raw code_risk from low, medium, high.",
            "Task 3: infer one raw recommended_action from PASSIVE_STATUS_TAG, FATIGUE_AWARENESS, CODE_QUALITY_WARNING.",
            "Task 4: output one code_quality_suggestion string.",
        ],
        "decision_rubric": [
            "Read scene_summary first, then fatigue_summary, then feature_evidence, and finally code_packet.",
            "Use fatigue_summary score sequence to decide fatigue_label; the final score band is closest to commit time.",
            "The fatigue score has already been computed from physiological and keyboard features.",
            "Use feature_evidence only to explain the fatigue score pattern, never to override the score band or infer a different fatigue_label.",
            "Use code_packet to judge visible code-quality debt: readability, maintainability, brittleness, over-specific logic, and future risk.",
            "Do not write line-by-line review comments, patches, or test requests; only fill code_quality_suggestion when a code-quality warning is selected.",
            "Choose the lightest useful action.",
        ],
        "fatigue_label_definition": {
            label: (
                f"{spec['title_en']} (score band {spec['score_band']}). "
                f"{spec['description_en']}"
            )
            for label, spec in FATIGUE_LEVEL_SEMANTICS.items()
        },
        "action_definition": {
            "PASSIVE_STATUS_TAG": "Do not interrupt the developer. Only attach a fatigue/status tag to the commit record.",
            "FATIGUE_AWARENESS": "Show a lightweight UI reminder about the developer fatigue state. This is not a code-risk warning.",
            "CODE_QUALITY_WARNING": "Show a stronger UI warning because visible code-quality risk exists.",
        },
        "evidence_packet": {
            "scene_summary": None,
            "fatigue_summary": None,
            "feature_evidence": [],
            "code_packet": {
                "commit_message": "",
                "diff_stats": {
                    "files": None,
                    "added": None,
                    "deleted": None,
                },
                "focus_blocks": [],
            },
        },
        "output_schema": {
            "llm_inference": {
                "fatigue_label": "awake | mild | heavy",
                "code_risk": "low | medium | high",
                "recommended_action": "PASSIVE_STATUS_TAG | FATIGUE_AWARENESS | CODE_QUALITY_WARNING",
                "cot": "short reasoning chain grounded in the packet",
                "code_quality_suggestion": "one concise sentence for CODE_QUALITY_WARNING, otherwise No code-quality warning.",
            }
        },
    }


def build_llm_output_template() -> dict[str, Any]:
    return {
        "llm_inference": {
            "fatigue_label": None,
            "code_risk": None,
            "recommended_action": None,
            "cot": None,
            "code_quality_suggestion": None,
        },
    }


def _safe_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _llm_inference_payload(llm_output_payload: dict[str, Any]) -> dict[str, Any]:
    inference = _safe_dict(llm_output_payload.get("llm_inference"))
    fatigue_label = inference.get("fatigue_label")
    code_risk = inference.get("code_risk")
    action_label = inference.get("recommended_action")
    cot = inference.get("cot")
    suggestion = inference.get("code_quality_suggestion")
    if fatigue_label not in FATIGUE_MENU:
        raise ValueError(f"Invalid fatigue_label in llm_output.json: {fatigue_label!r}")
    if code_risk not in CODE_RISK_MENU:
        raise ValueError(f"Invalid code_risk in llm_output.json: {code_risk!r}")
    if action_label not in ACTION_MENU:
        raise ValueError(f"Invalid recommended_action in llm_output.json: {action_label!r}")
    return {
        "fatigue_label": fatigue_label,
        "code_risk": code_risk,
        "recommended_action": action_label,
        "cot": cot if isinstance(cot, str) else "",
        "code_quality_suggestion": (
            suggestion
            if isinstance(suggestion, str) and suggestion.strip()
            else "No code-quality warning."
        ),
    }


def action_from_labels(fatigue_label: str, code_risk: str) -> str:
    if code_risk in {"medium", "high"}:
        return "CODE_QUALITY_WARNING"
    if fatigue_label == "heavy":
        return "FATIGUE_AWARENESS"
    return "PASSIVE_STATUS_TAG"


def _top_feature_items(fatigue_packet: dict[str, Any]) -> list[dict[str, Any]]:
    top_feature_contrib = fatigue_packet.get("top_feature_contrib", [])
    if not isinstance(top_feature_contrib, list):
        return []

    items: list[dict[str, Any]] = []
    for item in top_feature_contrib[:3]:
        if not isinstance(item, dict):
            continue
        items.append(
            {
                "feature": item.get("feature"),
                "meaning": item.get("meaning"),
                "share_pct": item.get("share_pct"),
                "delta_pct": item.get("delta_pct"),
            }
        )
    return items


def build_stage2_ui_payload(
    participant_id: str,
    session_id: str,
    task_id: str,
    llm_output_payload: dict[str, Any],
    rollup_payload: dict[str, Any],
) -> dict[str, Any]:
    inference = _llm_inference_payload(llm_output_payload)
    fatigue_label = str(inference["fatigue_label"])
    action_label = str(inference["recommended_action"])
    code_risk = str(inference["code_risk"])

    context_packet = _safe_dict(rollup_payload.get("context_packet"))
    fatigue_packet = _safe_dict(rollup_payload.get("fatigue_packet"))
    code_packet = _safe_dict(rollup_payload.get("code_packet"))
    semantic = FATIGUE_LEVEL_SEMANTICS.get(fatigue_label, {})

    summary = {
        "scene": {
            "work_clock": context_packet.get("work_clock"),
            "work_place": context_packet.get("work_place"),
            "sleep_last_night_min": context_packet.get("sleep_last_night_min"),
            "continuous_coding_min": context_packet.get("continuous_coding_min"),
            "scene_summary": _safe_dict(context_packet.get("scene_semantics")).get("scene_summary"),
        },
        "fatigue": {
            "label": fatigue_label,
            "score_band": semantic.get("score_band"),
            "semantic_title_en": semantic.get("title_en"),
            "semantic_description_en": semantic.get("description_en"),
            "fatigue_score_seq": fatigue_packet.get("fatigue_score_seq", []),
            "fatigue_summary": fatigue_packet.get("fatigue_summary"),
            "feature_evidence": fatigue_packet.get("feature_evidence_summary", []),
            "top_feature_contrib": fatigue_packet.get("top_feature_contrib", []),
        },
        "feature_evidence": _top_feature_items(fatigue_packet),
        "code": {
            "commit_message": code_packet.get("commit_message"),
            "diff_stats": _safe_dict(code_packet.get("diff_stats")),
            "focus_blocks": code_packet.get("focus_blocks", []),
        },
    }
    return {
        "participant_id": participant_id,
        "session_id": session_id,
        "task_id": task_id,
        "llm_inference": inference,
        "final_display": {
            "fatigue_label": fatigue_label,
            "code_risk": code_risk,
            "action_label": action_label,
            "cot": inference["cot"],
            "code_quality_suggestion": inference["code_quality_suggestion"],
            "summary": summary,
        },
    }


def build_post_commit_decision_template(participant_id: str, session_id: str, task_id: str) -> dict[str, Any]:
    return {
        "participant_id": participant_id,
        "session_id": session_id,
        "task_id": task_id,
        "original_llm_inference": {},
        "final_fatigue_label": None,
        "final_code_risk": None,
        "final_action": None,
        "ui_mode": None,
        "shown_to_user": False,
        "manual_edit": False,
        "rejected_fields": [],
        "cot": None,
        "code_quality_suggestion": None,
        "fatigue_evidence": {
            "scene": {},
            "fatigue_summary": None,
            "fatigue_score_seq": [],
            "feature_evidence": [],
        },
        "commit_message_trailers": {},
        "commit_message_path": None,
        "updated_git_commit_message": False,
    }


def build_evaluation_template(participant_id: str, session_id: str, task_id: str) -> dict[str, Any]:
    return {
        "participant_id": participant_id,
        "session_id": session_id,
        "task_id": task_id,
        "final_fatigue_label": None,
        "final_code_risk": None,
        "final_action": None,
        "ui_mode": None,
        "shown_to_user": None,
        "accepted": None,
        "manual_edit": None,
        "rejected_fields": [],
        "fatigue_fit": None,
        "code_risk_fit": None,
        "action_fit": None,
        "evidence_fit": None,
        "reasoning_fit": None,
        "helpfulness": None,
    }


def build_all_stage2_templates(participant_id: str, session_id: str, task_id: str) -> dict[str, dict[str, Any]]:
    return {
        "capture.json": build_capture_template(participant_id, session_id, task_id),
        "feature.json": build_feature_template(participant_id, session_id, task_id),
        "window_model.json": build_window_model_template(participant_id, session_id, task_id),
        "rollup.json": build_rollup_template(participant_id, session_id, task_id),
        "llm_input.json": build_llm_input_template(participant_id, session_id, task_id),
        "llm_output.json": build_llm_output_template(),
        "post_commit_decision.json": build_post_commit_decision_template(participant_id, session_id, task_id),
        "evaluation.json": build_evaluation_template(participant_id, session_id, task_id),
    }


def iter_schedule_sessions() -> list[tuple[dict[str, str], Path]]:
    return [(row, session_dir(row["participant_id"], row["session_id"])) for row in load_schedule_rows()]


def load_stage1_feature_order() -> list[str]:
    if STAGE1_FEATURE_ORDER_PATH.exists():
        return list(read_json(STAGE1_FEATURE_ORDER_PATH))
    if STAGE1_FEATURE_ORDER_FALLBACK_PATH.exists():
        return list(read_json(STAGE1_FEATURE_ORDER_FALLBACK_PATH))
    return list(STAGE1_FEATURE_ORDER)
