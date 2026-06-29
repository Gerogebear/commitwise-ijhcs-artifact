from __future__ import annotations

import argparse
import csv
import json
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
    ACTION_MENU,
    ARTIFACT_REPORTS_DIR,
    clear_windows_file_attributes,
    ensure_dirs,
    evaluation_path,
    iter_schedule_sessions,
    llm_output_path,
    read_json,
)


COMMIT_TABLE_COLUMNS = [
    "participant_id",
    "session_id",
    "task_id",
    "final_fatigue_label",
    "final_code_risk",
    "final_action",
    "ui_mode",
    "shown_to_user",
    "accepted",
    "manual_edit",
    "rejected_fields",
    "fatigue_fit",
    "code_risk_fit",
    "action_fit",
    "evidence_fit",
    "reasoning_fit",
    "helpfulness",
]

ACTION_INTENSITY = {
    "PASSIVE_STATUS_TAG": 1,
    "FATIGUE_AWARENESS": 2,
    "CODE_QUALITY_WARNING": 3,
}
RATING_FIELDS = (
    "fatigue_fit",
    "code_risk_fit",
    "action_fit",
    "evidence_fit",
    "reasoning_fit",
    "helpfulness",
)


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clear_windows_file_attributes(path)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clear_windows_file_attributes(path)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _session_matches(row: dict[str, str], participant: str | None, session: str | None) -> bool:
    if participant and row["participant_id"] != participant:
        return False
    if session and row["session_id"] != session:
        return False
    return True


def _session_index(session_id: str) -> int:
    digits = "".join(ch for ch in session_id if ch.isdigit())
    return int(digits) if digits else 0


def _load_commit_row(row: dict[str, str]) -> dict[str, Any] | None:
    participant_id = row["participant_id"]
    session_id = row["session_id"]
    task_id = row["task_id"]
    llm_file = llm_output_path(participant_id, session_id)
    if not llm_file.exists():
        return None

    llm_payload = read_json(llm_file)
    inference = llm_payload.get("llm_inference", {})
    if not isinstance(inference, dict):
        return None

    evaluation_file = evaluation_path(participant_id, session_id)
    evaluation_payload = read_json(evaluation_file) if evaluation_file.exists() else {}
    if not isinstance(evaluation_payload, dict):
        evaluation_payload = {}

    rejected_fields = evaluation_payload.get("rejected_fields", [])
    if isinstance(rejected_fields, list):
        rejected_fields_text = ";".join(str(item) for item in rejected_fields)
    else:
        rejected_fields_text = str(rejected_fields or "")

    manual_edit = evaluation_payload.get("manual_edit")
    accepted = evaluation_payload.get("accepted")
    if accepted is None and manual_edit is not None:
        accepted = not bool(manual_edit)

    return {
        "participant_id": participant_id,
        "session_id": session_id,
        "task_id": task_id,
        "final_fatigue_label": evaluation_payload.get("final_fatigue_label") or inference.get("fatigue_label"),
        "final_code_risk": evaluation_payload.get("final_code_risk") or inference.get("code_risk"),
        "final_action": evaluation_payload.get("final_action") or inference.get("recommended_action"),
        "ui_mode": evaluation_payload.get("ui_mode"),
        "shown_to_user": evaluation_payload.get("shown_to_user"),
        "accepted": accepted,
        "manual_edit": manual_edit,
        "rejected_fields": rejected_fields_text,
        "fatigue_fit": evaluation_payload.get("fatigue_fit", evaluation_payload.get("tag_fit")),
        "code_risk_fit": evaluation_payload.get("code_risk_fit"),
        "action_fit": evaluation_payload.get("action_fit"),
        "evidence_fit": evaluation_payload.get("evidence_fit"),
        "reasoning_fit": evaluation_payload.get("reasoning_fit"),
        "helpfulness": evaluation_payload.get("helpfulness"),
    }


def _fit_trajectory_rows(commit_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in commit_rows:
        grouped.setdefault(str(row["participant_id"]), []).append(row)

    for participant_id, participant_rows in grouped.items():
        participant_rows.sort(key=lambda item: _session_index(str(item["session_id"])))
        cumulative = {field_name: 0.0 for field_name in RATING_FIELDS}
        counts = {field_name: 0 for field_name in RATING_FIELDS}
        for index, row in enumerate(participant_rows, start=1):
            out: dict[str, Any] = {
                "participant_id": participant_id,
                "session_id": row["session_id"],
                "session_index": index,
            }
            for field_name in RATING_FIELDS:
                value = row.get(field_name)
                if isinstance(value, int):
                    cumulative[field_name] += value
                    counts[field_name] += 1
                out[field_name] = value
                out[f"cumulative_{field_name}"] = round(cumulative[field_name] / counts[field_name], 6) if counts[field_name] else None
            rows.append(out)
    return rows


def _level_action_trajectory_rows(commit_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in commit_rows:
        grouped.setdefault(str(row["participant_id"]), []).append(row)

    for participant_id, participant_rows in grouped.items():
        participant_rows.sort(key=lambda item: _session_index(str(item["session_id"])))
        state: dict[str, tuple[int, int]] = {}
        for index, row in enumerate(participant_rows, start=1):
            fatigue_label = str(row.get("final_fatigue_label") or "")
            final_action = str(row.get("final_action") or "")
            action_intensity = ACTION_INTENSITY.get(final_action)
            if not fatigue_label or action_intensity is None:
                continue
            cumulative_sum, occurrences = state.get(fatigue_label, (0, 0))
            cumulative_sum += action_intensity
            occurrences += 1
            state[fatigue_label] = (cumulative_sum, occurrences)
            rows.append(
                {
                    "participant_id": participant_id,
                    "session_id": row["session_id"],
                    "session_index": index,
                    "fatigue_label": fatigue_label,
                    "final_code_risk": row.get("final_code_risk"),
                    "final_action": final_action,
                    "action_intensity": action_intensity,
                    "level_occurrences": occurrences,
                    "cumulative_action_intensity": round(cumulative_sum / occurrences, 6),
                }
            )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Write Stage 2 LLM/UI/evaluation reports.")
    parser.add_argument("--participant", help="Optional participant id such as P01")
    parser.add_argument("--session", help="Optional session id such as S01")
    args = parser.parse_args()

    ensure_dirs()
    schedule_rows = [row for row, _ in iter_schedule_sessions() if _session_matches(row, args.participant, args.session)]

    commit_rows = [loaded for row in schedule_rows if (loaded := _load_commit_row(row)) is not None]
    fit_rows = _fit_trajectory_rows(commit_rows)
    fatigue_counts: dict[str, int] = {}
    code_risk_counts: dict[str, int] = {}
    action_counts = {action: 0 for action in ACTION_MENU}
    rating_sums = {field_name: 0 for field_name in RATING_FIELDS}
    rating_counts = {field_name: 0 for field_name in RATING_FIELDS}
    usage_counts = {
        "shown_to_user": 0,
        "accepted": 0,
        "manual_edit": 0,
    }
    rejected_field_counts: dict[str, int] = {}

    for row in commit_rows:
        fatigue_label = row.get("final_fatigue_label")
        code_risk = row.get("final_code_risk")
        final_action = row.get("final_action")
        if fatigue_label:
            fatigue_counts[str(fatigue_label)] = fatigue_counts.get(str(fatigue_label), 0) + 1
        if code_risk:
            code_risk_counts[str(code_risk)] = code_risk_counts.get(str(code_risk), 0) + 1
        if final_action in action_counts:
            action_counts[str(final_action)] += 1
        if row.get("shown_to_user") is True:
            usage_counts["shown_to_user"] += 1
        if row.get("accepted") is True:
            usage_counts["accepted"] += 1
        if row.get("manual_edit") is True:
            usage_counts["manual_edit"] += 1
        rejected_fields = str(row.get("rejected_fields") or "")
        for field_name in [item for item in rejected_fields.split(";") if item]:
            rejected_field_counts[field_name] = rejected_field_counts.get(field_name, 0) + 1
        for field_name in RATING_FIELDS:
            value = row.get(field_name)
            if isinstance(value, int):
                rating_sums[field_name] += value
                rating_counts[field_name] += 1

    action_rows = [
        {
            "final_action": action,
            "total_sessions": action_counts[action],
            "share": round(action_counts[action] / len(commit_rows), 6) if commit_rows else None,
        }
        for action in ACTION_MENU
    ]
    distribution_payload = {
        "session_count": len(commit_rows),
        "fatigue_label_counts": fatigue_counts,
        "code_risk_counts": code_risk_counts,
        "action_counts": action_counts,
        "usage_counts": usage_counts,
        "rejected_field_counts": rejected_field_counts,
        "mean_fit_ratings": {
            field_name: round(rating_sums[field_name] / rating_counts[field_name], 6) if rating_counts[field_name] else None
            for field_name in RATING_FIELDS
        },
    }

    _write_csv(ARTIFACT_REPORTS_DIR / "stage2_commit_table.csv", COMMIT_TABLE_COLUMNS, commit_rows)
    _write_csv(ARTIFACT_REPORTS_DIR / "stage2_action_counts.csv", ["final_action", "total_sessions", "share"], action_rows)
    _write_csv(
        ARTIFACT_REPORTS_DIR / "stage2_fit_trajectory.csv",
        [
            "participant_id",
            "session_id",
            "session_index",
            *RATING_FIELDS,
            *(f"cumulative_{field_name}" for field_name in RATING_FIELDS),
        ],
        fit_rows,
    )
    _write_json(ARTIFACT_REPORTS_DIR / "stage2_score_distribution.json", distribution_payload)

    print(f"Wrote {ARTIFACT_REPORTS_DIR / 'stage2_commit_table.csv'}")
    print(f"Wrote {ARTIFACT_REPORTS_DIR / 'stage2_action_counts.csv'}")
    print(f"Wrote {ARTIFACT_REPORTS_DIR / 'stage2_fit_trajectory.csv'}")
    print(f"Wrote {ARTIFACT_REPORTS_DIR / 'stage2_score_distribution.json'}")


if __name__ == "__main__":
    main()
