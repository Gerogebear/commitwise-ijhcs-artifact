from __future__ import annotations

import argparse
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
    action_from_labels,
    build_evaluation_template,
    build_stage2_ui_payload,
    ensure_dirs,
    evaluation_path,
    iter_schedule_sessions,
    llm_output_path,
    read_json,
    rollup_path,
    write_json,
)


RATING_FIELDS = (
    "fatigue_fit",
    "code_risk_fit",
    "action_fit",
    "evidence_fit",
    "reasoning_fit",
    "helpfulness",
)


def _rating(value: int | None) -> int | None:
    if value is None:
        return None
    return max(1, min(7, int(value)))


def _ratings_from_args(args: argparse.Namespace) -> dict[str, int | None]:
    return {
        "fatigue_fit": _rating(args.fatigue_fit),
        "code_risk_fit": _rating(args.code_risk_fit),
        "action_fit": _rating(args.action_fit),
        "evidence_fit": _rating(args.evidence_fit),
        "reasoning_fit": _rating(args.reasoning_fit),
        "helpfulness": _rating(args.helpfulness),
    }


def _write_evaluation(
    participant_id: str,
    session_id: str,
    task_id: str,
    stage2_ui_payload: dict[str, Any],
    ratings: dict[str, int | None],
    preserve_existing_ratings: bool,
    shown_to_user: bool = False,
    manual_edit: bool = False,
    rejected_fields: list[str] | None = None,
) -> None:
    eval_file = evaluation_path(participant_id, session_id)
    existing = read_json(eval_file) if eval_file.exists() else {}
    final_display = stage2_ui_payload.get("final_display", {})
    if not isinstance(final_display, dict):
        final_display = {}

    payload = build_evaluation_template(participant_id, session_id, task_id)
    payload["final_fatigue_label"] = final_display.get("fatigue_label")
    payload["final_code_risk"] = final_display.get("code_risk")
    payload["final_action"] = final_display.get("action_label")
    payload["ui_mode"] = final_display.get("action_label")
    payload["shown_to_user"] = shown_to_user
    payload["accepted"] = not manual_edit
    payload["manual_edit"] = manual_edit
    payload["rejected_fields"] = rejected_fields or []
    for field_name in RATING_FIELDS:
        payload[field_name] = ratings.get(field_name)
        if payload[field_name] is None and preserve_existing_ratings and isinstance(existing, dict):
            payload[field_name] = existing.get(field_name)
    write_json(eval_file, payload)


def main() -> None:
    parser = argparse.ArgumentParser(description="Show the Stage 2 LLM-driven UI and write evaluation.json.")
    parser.add_argument("--participant", help="Optional participant id such as P01")
    parser.add_argument("--session", help="Optional session id such as S01")
    parser.add_argument("--use-ui", action="store_true", help="Open the final UI and collect session-end ratings.")
    parser.add_argument("--fatigue-fit", type=int, help="Optional non-UI fatigue_fit rating, 1-7.")
    parser.add_argument("--code-risk-fit", type=int, help="Optional non-UI code_risk_fit rating, 1-7.")
    parser.add_argument("--action-fit", type=int, help="Optional non-UI action_fit rating, 1-7.")
    parser.add_argument("--evidence-fit", type=int, help="Optional non-UI evidence_fit rating, 1-7.")
    parser.add_argument("--reasoning-fit", type=int, help="Optional non-UI reasoning_fit rating, 1-7.")
    parser.add_argument("--helpfulness", type=int, help="Optional non-UI helpfulness rating, 1-7.")
    parser.add_argument("--clear-ratings", action="store_true", help="Clear session-end rating fields when syncing evaluation.json without UI.")
    args = parser.parse_args()

    ensure_dirs()
    processed = 0
    skipped = 0

    for row, _ in iter_schedule_sessions():
        participant_id = row["participant_id"]
        session_id = row["session_id"]
        task_id = row["task_id"]
        if args.participant and participant_id != args.participant:
            continue
        if args.session and session_id != args.session:
            continue

        llm_file = llm_output_path(participant_id, session_id)
        rollup_file = rollup_path(participant_id, session_id)
        if not (llm_file.exists() and rollup_file.exists()):
            skipped += 1
            continue

        stage2_ui_payload = build_stage2_ui_payload(
            participant_id,
            session_id,
            task_id,
            read_json(llm_file),
            read_json(rollup_file),
        )
        ratings = _ratings_from_args(args)
        shown_to_user = False
        manual_edit = False
        rejected_fields: list[str] = []

        if args.use_ui:
            from ui.post_commit_form import show_post_commit_form
            from ui.session_end_form import show_session_end_form

            final_display = stage2_ui_payload.get("final_display", {})
            if isinstance(final_display, dict):
                final_display["action_label"] = action_from_labels(
                    str(final_display.get("fatigue_label")),
                    str(final_display.get("code_risk")),
                )
                if final_display.get("action_label") != "PASSIVE_STATUS_TAG":
                    shown_to_user = True
                    decision_result = show_post_commit_form(
                        participant_id,
                        session_id,
                        task_id,
                        stage2_ui_payload,
                        confirm_text="Save Evaluation",
                        cancel_text="Cancel",
                    )
                    if decision_result is None:
                        raise SystemExit("Stage 2 post-commit UI was cancelled.")
                    final_display["fatigue_label"] = decision_result.final_fatigue_label
                    final_display["code_risk"] = decision_result.final_code_risk
                    final_display["action_label"] = decision_result.final_action
                    manual_edit = decision_result.manual_edit
                    rejected_fields = decision_result.rejected_fields
            rating_result = show_session_end_form(participant_id, session_id, stage2_ui_payload)
            if rating_result is None:
                raise SystemExit("Stage 2 evaluation was cancelled.")
            ratings = {
                "fatigue_fit": rating_result.fatigue_fit,
                "code_risk_fit": rating_result.code_risk_fit,
                "action_fit": rating_result.action_fit,
                "evidence_fit": rating_result.evidence_fit,
                "reasoning_fit": rating_result.reasoning_fit,
                "helpfulness": rating_result.helpfulness,
            }

        preserve_existing = not args.clear_ratings
        _write_evaluation(
            participant_id,
            session_id,
            task_id,
            stage2_ui_payload,
            ratings,
            preserve_existing,
            shown_to_user=shown_to_user,
            manual_edit=manual_edit,
            rejected_fields=rejected_fields,
        )
        processed += 1

    print(f"Wrote Stage 2 evaluation.json for {processed} session(s).")
    if skipped:
        print(f"Skipped {skipped} session(s) without llm_output.json or rollup.json.")


if __name__ == "__main__":
    main()
