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
    build_stage2_ui_payload,
    llm_output_path,
    post_commit_decision_path,
    read_json,
    rollup_path,
)
from stage2.run_post_commit_decision import (  # noqa: E402
    build_commitwise_trailers,
    write_decision_and_evaluation,
)


def _load_stage2_ui_payload(participant_id: str, session_id: str, task_id: str) -> dict[str, Any]:
    return build_stage2_ui_payload(
        participant_id,
        session_id,
        task_id,
        read_json(llm_output_path(participant_id, session_id)),
        read_json(rollup_path(participant_id, session_id)),
    )


def _apply_decision_to_payload(stage2_ui_payload: dict[str, Any], decision_payload: dict[str, Any]) -> dict[str, Any]:
    final_display = stage2_ui_payload.get("final_display", {})
    if not isinstance(final_display, dict):
        return stage2_ui_payload
    fatigue_label = decision_payload.get("final_fatigue_label") or final_display.get("fatigue_label")
    code_risk = decision_payload.get("final_code_risk") or final_display.get("code_risk")
    final_display["fatigue_label"] = fatigue_label
    final_display["code_risk"] = code_risk
    final_display["action_label"] = decision_payload.get("final_action") or action_from_labels(
        str(fatigue_label),
        str(code_risk),
    )
    final_display["cot"] = decision_payload.get("cot") or final_display.get("cot")
    final_display["code_quality_suggestion"] = (
        decision_payload.get("code_quality_suggestion")
        or final_display.get("code_quality_suggestion")
        or "No code-quality warning."
    )
    return stage2_ui_payload


def _print_decision(decision_payload: dict[str, Any]) -> None:
    print(f"participant_id: {decision_payload.get('participant_id')}")
    print(f"session_id: {decision_payload.get('session_id')}")
    print(f"task_id: {decision_payload.get('task_id')}")
    print(f"fatigue_label: {decision_payload.get('final_fatigue_label')}")
    print(f"code_risk: {decision_payload.get('final_code_risk')}")
    print(f"action: {decision_payload.get('final_action')}")
    print(f"shown_to_user: {decision_payload.get('shown_to_user')}")
    print(f"manual_edit: {decision_payload.get('manual_edit')}")
    print("")
    print("COT")
    print(decision_payload.get("cot") or "")
    print("")
    fatigue_evidence = decision_payload.get("fatigue_evidence", {})
    if isinstance(fatigue_evidence, dict):
        print("Fatigue Evidence")
        scene = fatigue_evidence.get("scene", {})
        if isinstance(scene, dict):
            print(scene.get("scene_summary") or "No scene summary available.")
        print(fatigue_evidence.get("fatigue_summary") or "No fatigue summary available.")
        feature_evidence = fatigue_evidence.get("feature_evidence", [])
        if isinstance(feature_evidence, list):
            for item in feature_evidence:
                print(f"- {item}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Show or edit a saved Stage 2 post-commit decision.")
    parser.add_argument("--participant", required=True, help="Participant id such as P03.")
    parser.add_argument("--session", required=True, help="Session id such as S08.")
    parser.add_argument("--task", help="Optional task id. Defaults to the value saved in post_commit_decision.json.")
    parser.add_argument("--no-ui", action="store_true", help="Print the saved decision instead of opening the UI.")
    args = parser.parse_args()

    decision_file = post_commit_decision_path(args.participant, args.session)
    if not decision_file.exists():
        raise SystemExit(f"post_commit_decision.json does not exist: {decision_file}")
    decision_payload = read_json(decision_file)
    task_id = args.task or decision_payload.get("task_id")
    if not isinstance(task_id, str) or not task_id:
        raise SystemExit("Task id is missing; pass --task.")

    if args.no_ui:
        _print_decision(decision_payload)
        return

    stage2_ui_payload = _apply_decision_to_payload(
        _load_stage2_ui_payload(args.participant, args.session, task_id),
        decision_payload,
    )

    from ui.post_commit_form import show_post_commit_form

    result = show_post_commit_form(
        args.participant,
        args.session,
        task_id,
        stage2_ui_payload,
        confirm_text="Save Decision",
        cancel_text="Close",
    )
    if result is None:
        return

    decision_payload["final_fatigue_label"] = result.final_fatigue_label
    decision_payload["final_code_risk"] = result.final_code_risk
    decision_payload["final_action"] = result.final_action
    decision_payload["manual_edit"] = bool(result.manual_edit or decision_payload.get("manual_edit"))
    decision_payload["rejected_fields"] = sorted(
        set(decision_payload.get("rejected_fields", [])) | set(result.rejected_fields)
    )
    decision_payload["commit_message_trailers"] = build_commitwise_trailers(
        result.final_fatigue_label,
        result.final_code_risk,
        result.final_action,
        f"{args.participant}/{args.session}",
    )
    write_decision_and_evaluation(decision_payload)
    print(f"Updated {decision_file}")


if __name__ == "__main__":
    main()
