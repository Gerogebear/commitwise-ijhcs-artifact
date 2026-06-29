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
    ARTIFACT_REPORTS_DIR,
    capture_path,
    ensure_dirs,
    evaluation_path,
    feature_path,
    iter_schedule_sessions,
    llm_input_path,
    llm_output_path,
    post_commit_decision_path,
    read_json,
    rollup_path,
    window_model_path,
)


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate Stage 2 packets and source coverage.")
    args = parser.parse_args()

    ensure_dirs()
    qc_rows: list[dict[str, Any]] = []
    missing_rows: list[dict[str, Any]] = []

    for row, _ in iter_schedule_sessions():
        participant_id = row["participant_id"]
        session_id = row["session_id"]
        task_id = row["task_id"]

        capture_file = capture_path(participant_id, session_id)
        feature_file = feature_path(participant_id, session_id)
        window_model_file = window_model_path(participant_id, session_id)
        rollup_file = rollup_path(participant_id, session_id)
        llm_input_file = llm_input_path(participant_id, session_id)
        llm_output_file = llm_output_path(participant_id, session_id)
        post_commit_file = post_commit_decision_path(participant_id, session_id)
        evaluation_file = evaluation_path(participant_id, session_id)

        capture_payload = read_json(capture_file) if capture_file.exists() else {}
        rollup_payload = read_json(rollup_file) if rollup_file.exists() else {}
        llm_output_payload = read_json(llm_output_file) if llm_output_file.exists() else {}
        post_commit_payload = read_json(post_commit_file) if post_commit_file.exists() else {}
        evaluation_payload = read_json(evaluation_file) if evaluation_file.exists() else {}

        score_seq = rollup_payload.get("fatigue_packet", {}).get("fatigue_score_seq", [])
        has_score_seq = any(isinstance(value, (int, float)) for value in score_seq)
        session_context = capture_payload.get("session_context", {}) if isinstance(capture_payload.get("session_context"), dict) else {}
        has_manual_context = (
            session_context.get("sleep_last_night_min") is not None
            or bool(session_context.get("work_place"))
        )
        code_packet = rollup_payload.get("code_packet", {}) if isinstance(rollup_payload.get("code_packet"), dict) else {}
        diff_stats = code_packet.get("diff_stats", {}) if isinstance(code_packet.get("diff_stats"), dict) else {}
        has_code_evidence = bool(
            code_packet.get("commit_message")
            or diff_stats.get("files") is not None
            or diff_stats.get("added") is not None
            or diff_stats.get("deleted") is not None
            or code_packet.get("focus_blocks")
        )
        llm_inference = llm_output_payload.get("llm_inference", {}) if isinstance(llm_output_payload.get("llm_inference"), dict) else {}
        has_llm_inference = bool(
            llm_inference.get("fatigue_label")
            and llm_inference.get("code_risk")
            and llm_inference.get("recommended_action")
            and llm_inference.get("cot")
            and llm_inference.get("code_quality_suggestion")
        )
        has_post_commit_decision = bool(
            post_commit_payload.get("final_fatigue_label")
            and post_commit_payload.get("final_code_risk")
            and post_commit_payload.get("final_action")
        )
        has_evaluation = bool(
            evaluation_payload.get("final_fatigue_label")
            and evaluation_payload.get("final_code_risk")
            and evaluation_payload.get("final_action")
        )

        qc_rows.append(
            {
                "participant_id": participant_id,
                "session_id": session_id,
                "task_id": task_id,
                "feature_exists": feature_file.exists(),
                "window_model_exists": window_model_file.exists(),
                "rollup_exists": rollup_file.exists(),
                "llm_input_exists": llm_input_file.exists(),
                "llm_output_exists": llm_output_file.exists(),
                "post_commit_decision_exists": post_commit_file.exists(),
                "evaluation_exists": evaluation_file.exists(),
                "has_score_seq": has_score_seq,
                "has_manual_context": has_manual_context,
                "has_code_evidence": has_code_evidence,
                "has_llm_inference": has_llm_inference,
                "has_post_commit_decision": has_post_commit_decision,
                "has_evaluation": has_evaluation,
            }
        )

        if not has_manual_context:
            missing_rows.append(
                {
                    "participant_id": participant_id,
                    "session_id": session_id,
                    "task_id": task_id,
                    "missing_type": "capture_context",
                }
            )
        if not has_code_evidence:
            missing_rows.append(
                {
                    "participant_id": participant_id,
                    "session_id": session_id,
                    "task_id": task_id,
                    "missing_type": "rollup_code_packet",
                }
            )

    qc_csv = ARTIFACT_REPORTS_DIR / "stage2_qc_report.csv"
    missing_csv = ARTIFACT_REPORTS_DIR / "stage2_missing_sources.csv"
    qc_json = ARTIFACT_REPORTS_DIR / "stage2_qc_summary.json"

    _write_csv(
        qc_csv,
        [
            "participant_id",
            "session_id",
            "task_id",
            "feature_exists",
            "window_model_exists",
            "rollup_exists",
            "llm_input_exists",
            "llm_output_exists",
            "post_commit_decision_exists",
            "evaluation_exists",
            "has_score_seq",
            "has_manual_context",
            "has_code_evidence",
            "has_llm_inference",
            "has_post_commit_decision",
            "has_evaluation",
        ],
        qc_rows,
    )
    _write_csv(
        missing_csv,
        ["participant_id", "session_id", "task_id", "missing_type"],
        missing_rows,
    )

    summary = {
        "session_count": len(qc_rows),
        "sessions_with_score_seq": sum(1 for row in qc_rows if row["has_score_seq"]),
        "sessions_with_manual_context": sum(1 for row in qc_rows if row["has_manual_context"]),
        "sessions_with_code_evidence": sum(1 for row in qc_rows if row["has_code_evidence"]),
        "sessions_with_llm_inference": sum(1 for row in qc_rows if row["has_llm_inference"]),
        "sessions_with_post_commit_decision": sum(1 for row in qc_rows if row["has_post_commit_decision"]),
        "sessions_with_evaluation": sum(1 for row in qc_rows if row["has_evaluation"]),
        "sessions_missing_source_packets": len({(row["participant_id"], row["session_id"]) for row in missing_rows}),
    }
    qc_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Wrote Stage 2 QC csv to {qc_csv}")
    print(f"Wrote Stage 2 missing-source csv to {missing_csv}")
    print(f"Wrote Stage 2 QC summary json to {qc_json}")


if __name__ == "__main__":
    main()
