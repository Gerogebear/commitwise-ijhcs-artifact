from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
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
    CODE_RISK_MENU,
    FATIGUE_MENU,
    action_from_labels,
    build_evaluation_template,
    build_post_commit_decision_template,
    build_stage2_ui_payload,
    capture_path,
    evaluation_path,
    llm_output_path,
    post_commit_decision_path,
    read_json,
    rollup_path,
    write_json,
)


TRAILER_KEYS = (
    "CommitWise-Fatigue",
    "CommitWise-Code-Risk",
    "CommitWise-Action",
    "CommitWise-Need-More-Evidence",
)
RATING_FIELDS = (
    "fatigue_fit",
    "code_risk_fit",
    "action_fit",
    "evidence_fit",
    "reasoning_fit",
    "helpfulness",
)
PIPELINE_SCRIPTS = (
    "extract_stage2_features.py",
    "predict_stage2_windows.py",
    "build_stage2_prompt.py",
)


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def strip_commitwise_trailers(message: str) -> str:
    lines = message.splitlines()
    filtered = [
        line
        for line in lines
        if not any(line.startswith(f"{key}:") for key in TRAILER_KEYS)
    ]
    while filtered and not filtered[-1].strip():
        filtered.pop()
    return "\n".join(filtered)


def build_commitwise_trailers(
    fatigue_label: str,
    code_risk: str,
    action_label: str,
    evidence_ref: str,
) -> dict[str, str]:
    return {
        "CommitWise-Fatigue": fatigue_label,
        "CommitWise-Code-Risk": code_risk,
        "CommitWise-Action": action_label,
        "CommitWise-Need-More-Evidence": evidence_ref,
    }


def append_commitwise_trailers(message: str, trailers: dict[str, str]) -> str:
    base = strip_commitwise_trailers(message)
    trailer_text = "\n".join(f"{key}: {value}" for key, value in trailers.items())
    if base:
        return f"{base}\n\n{trailer_text}\n"
    return f"{trailer_text}\n"


def _load_context(args: argparse.Namespace) -> dict[str, Any]:
    context: dict[str, Any] = {}
    if args.context:
        context_path = Path(args.context).resolve()
        if not context_path.exists():
            raise RuntimeError(f"CommitWise context file does not exist: {context_path}")
        loaded = json.loads(context_path.read_text(encoding="utf-8-sig"))
        if not isinstance(loaded, dict):
            raise RuntimeError(f"CommitWise context file is not a JSON object: {context_path}")
        context.update(loaded)

    for field_name, arg_name in (
        ("participant_id", "participant"),
        ("session_id", "session"),
        ("task_id", "task"),
        ("workspace_root", "workspace_root"),
    ):
        arg_value = getattr(args, arg_name, None)
        if arg_value:
            context[field_name] = arg_value

    missing = [field for field in ("participant_id", "session_id", "task_id") if not context.get(field)]
    if missing:
        raise RuntimeError(f"Missing CommitWise context field(s): {', '.join(missing)}")
    context.setdefault("workspace_root", str(ROOT_DIR))
    return context


def _run_script(
    workspace_root: Path,
    script_name: str,
    participant_id: str,
    session_id: str,
    extra_args: list[str] | None = None,
) -> None:
    command = [
        sys.executable,
        str(workspace_root / "stage2" / script_name),
        "--participant",
        participant_id,
        "--session",
        session_id,
    ]
    if extra_args:
        command.extend(extra_args)
    result = subprocess.run(
        command,
        cwd=str(workspace_root),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        details = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(f"{script_name} failed. {details}")


def _build_valid_ui_payload(participant_id: str, session_id: str, task_id: str) -> dict[str, Any] | None:
    llm_file = llm_output_path(participant_id, session_id)
    rollup_file = rollup_path(participant_id, session_id)
    if not (llm_file.exists() and rollup_file.exists()):
        return None
    try:
        return build_stage2_ui_payload(
            participant_id,
            session_id,
            task_id,
            read_json(llm_file),
            read_json(rollup_file),
        )
    except (OSError, ValueError, json.JSONDecodeError):
        return None


def _ensure_llm_payload(
    workspace_root: Path,
    participant_id: str,
    session_id: str,
    task_id: str,
    args: argparse.Namespace,
) -> dict[str, Any]:
    if args.use_existing_llm:
        payload = _build_valid_ui_payload(participant_id, session_id, task_id)
        if payload is not None:
            return payload

    capture_file = capture_path(participant_id, session_id)
    if not capture_file.exists():
        raise RuntimeError(f"capture.json does not exist for {participant_id}/{session_id}: {capture_file}")

    for script_name in PIPELINE_SCRIPTS:
        _run_script(workspace_root, script_name, participant_id, session_id)

    inference_args = [
        "--backend",
        args.backend,
        "--model",
        args.model,
        "--timeout-sec",
        str(args.timeout_sec),
        "--retries",
        str(args.retries),
    ]
    _run_script(workspace_root, "run_gemma4_inference.py", participant_id, session_id, inference_args)

    payload = _build_valid_ui_payload(participant_id, session_id, task_id)
    if payload is None:
        raise RuntimeError(f"Unable to build a valid Stage 2 UI payload for {participant_id}/{session_id}.")
    return payload


def _normalise_ui_payload_action(stage2_ui_payload: dict[str, Any]) -> str:
    final_display = stage2_ui_payload.get("final_display", {})
    if not isinstance(final_display, dict):
        raise RuntimeError("Stage 2 UI payload is missing final_display.")

    fatigue_label = final_display.get("fatigue_label")
    code_risk = final_display.get("code_risk")
    if fatigue_label not in FATIGUE_MENU:
        raise RuntimeError(f"Invalid fatigue_label: {fatigue_label!r}")
    if code_risk not in CODE_RISK_MENU:
        raise RuntimeError(f"Invalid code_risk: {code_risk!r}")

    action_label = action_from_labels(str(fatigue_label), str(code_risk))
    final_display["action_label"] = action_label
    return action_label


def _fatigue_evidence(stage2_ui_payload: dict[str, Any]) -> dict[str, Any]:
    final_display = stage2_ui_payload.get("final_display", {})
    summary = final_display.get("summary", {}) if isinstance(final_display, dict) else {}
    fatigue = summary.get("fatigue", {}) if isinstance(summary, dict) else {}
    scene = summary.get("scene", {}) if isinstance(summary, dict) else {}
    feature_evidence = fatigue.get("feature_evidence", []) if isinstance(fatigue, dict) else []
    if not isinstance(feature_evidence, list):
        feature_evidence = []
    return {
        "scene": scene if isinstance(scene, dict) else {},
        "fatigue_summary": fatigue.get("fatigue_summary") if isinstance(fatigue, dict) else None,
        "fatigue_score_seq": fatigue.get("fatigue_score_seq", []) if isinstance(fatigue, dict) else [],
        "feature_evidence": feature_evidence,
    }


def _write_evaluation_from_decision(decision_payload: dict[str, Any]) -> None:
    participant_id = str(decision_payload["participant_id"])
    session_id = str(decision_payload["session_id"])
    task_id = str(decision_payload["task_id"])
    eval_file = evaluation_path(participant_id, session_id)
    existing = read_json(eval_file) if eval_file.exists() else {}

    payload = build_evaluation_template(participant_id, session_id, task_id)
    payload["final_fatigue_label"] = decision_payload.get("final_fatigue_label")
    payload["final_code_risk"] = decision_payload.get("final_code_risk")
    payload["final_action"] = decision_payload.get("final_action")
    payload["ui_mode"] = decision_payload.get("ui_mode")
    payload["shown_to_user"] = decision_payload.get("shown_to_user")
    payload["manual_edit"] = decision_payload.get("manual_edit")
    payload["rejected_fields"] = decision_payload.get("rejected_fields", [])
    payload["accepted"] = not bool(decision_payload.get("manual_edit"))
    if isinstance(existing, dict):
        for field_name in RATING_FIELDS:
            payload[field_name] = existing.get(field_name)
    write_json(eval_file, payload)


def write_decision_and_evaluation(decision_payload: dict[str, Any]) -> None:
    decision_file = post_commit_decision_path(
        str(decision_payload["participant_id"]),
        str(decision_payload["session_id"]),
    )
    write_json(decision_file, decision_payload)
    _write_evaluation_from_decision(decision_payload)


def _build_decision_payload(
    participant_id: str,
    session_id: str,
    task_id: str,
    stage2_ui_payload: dict[str, Any],
    ui_mode: str,
    final_fatigue_label: str,
    final_code_risk: str,
    final_action: str,
    shown_to_user: bool,
    manual_edit: bool,
    rejected_fields: list[str],
    commit_message_path: Path | None,
    trailers: dict[str, str],
    updated_git_commit_message: bool,
) -> dict[str, Any]:
    final_display = stage2_ui_payload.get("final_display", {})
    inference = stage2_ui_payload.get("llm_inference", {})
    payload = build_post_commit_decision_template(participant_id, session_id, task_id)
    payload["original_llm_inference"] = inference if isinstance(inference, dict) else {}
    payload["final_fatigue_label"] = final_fatigue_label
    payload["final_code_risk"] = final_code_risk
    payload["final_action"] = final_action
    payload["ui_mode"] = ui_mode
    payload["shown_to_user"] = shown_to_user
    payload["manual_edit"] = manual_edit
    payload["rejected_fields"] = rejected_fields
    payload["cot"] = final_display.get("cot") if isinstance(final_display, dict) else None
    payload["code_quality_suggestion"] = (
        final_display.get("code_quality_suggestion") if isinstance(final_display, dict) else None
    )
    payload["fatigue_evidence"] = _fatigue_evidence(stage2_ui_payload)
    payload["commit_message_trailers"] = trailers
    payload["commit_message_path"] = str(commit_message_path) if commit_message_path else None
    payload["updated_git_commit_message"] = updated_git_commit_message
    return payload


def _final_labels_from_payload(stage2_ui_payload: dict[str, Any]) -> tuple[str, str, str]:
    final_display = stage2_ui_payload["final_display"]
    fatigue_label = str(final_display["fatigue_label"])
    code_risk = str(final_display["code_risk"])
    return fatigue_label, code_risk, action_from_labels(fatigue_label, code_risk)


def run_post_commit_decision(args: argparse.Namespace) -> int:
    context = _load_context(args)
    participant_id = str(context["participant_id"])
    session_id = str(context["session_id"])
    task_id = str(context["task_id"])
    workspace_root = Path(str(context.get("workspace_root") or ROOT_DIR)).resolve()
    commit_message_path = Path(args.commit_msg).resolve() if args.commit_msg else None

    stage2_ui_payload = _ensure_llm_payload(workspace_root, participant_id, session_id, task_id, args)
    ui_mode = _normalise_ui_payload_action(stage2_ui_payload)
    fatigue_label, code_risk, final_action = _final_labels_from_payload(stage2_ui_payload)
    shown_to_user = False
    manual_edit = False
    rejected_fields: list[str] = []

    if ui_mode != "PASSIVE_STATUS_TAG" and not args.no_ui:
        from ui.post_commit_form import show_post_commit_form

        form_result = show_post_commit_form(
            participant_id,
            session_id,
            task_id,
            stage2_ui_payload,
        )
        if form_result is None:
            raise RuntimeError("CommitWise post-commit support was cancelled by the user.")
        shown_to_user = True
        fatigue_label = form_result.final_fatigue_label
        code_risk = form_result.final_code_risk
        final_action = form_result.final_action
        manual_edit = form_result.manual_edit
        rejected_fields = form_result.rejected_fields

    if fatigue_label not in FATIGUE_MENU or code_risk not in CODE_RISK_MENU or final_action not in ACTION_MENU:
        raise RuntimeError("CommitWise final labels are invalid after UI confirmation.")

    trailers = build_commitwise_trailers(
        fatigue_label,
        code_risk,
        final_action,
        f"{participant_id}/{session_id}",
    )

    updated_git_commit_message = False
    if commit_message_path is not None:
        original_message = _read_text(commit_message_path)
        _write_text(commit_message_path, append_commitwise_trailers(original_message, trailers))
        updated_git_commit_message = True

    decision_payload = _build_decision_payload(
        participant_id=participant_id,
        session_id=session_id,
        task_id=task_id,
        stage2_ui_payload=stage2_ui_payload,
        ui_mode=ui_mode,
        final_fatigue_label=fatigue_label,
        final_code_risk=code_risk,
        final_action=final_action,
        shown_to_user=shown_to_user,
        manual_edit=manual_edit,
        rejected_fields=rejected_fields,
        commit_message_path=commit_message_path,
        trailers=trailers,
        updated_git_commit_message=updated_git_commit_message,
    )
    write_decision_and_evaluation(decision_payload)
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Stage 2 post-commit decision mechanism.")
    parser.add_argument("--commit-msg", help="Path to the git commit message file provided by commit-msg hook.")
    parser.add_argument("--context", help="Path to .git/commitwise_stage2_context.json.")
    parser.add_argument("--participant", help="Participant id fallback when --context is not used.")
    parser.add_argument("--session", help="Session id fallback when --context is not used.")
    parser.add_argument("--task", help="Task id fallback when --context is not used.")
    parser.add_argument("--workspace-root", help="Workspace root fallback when --context is not used.")
    parser.add_argument("--use-existing-llm", action="store_true", help="Use existing valid rollup/llm_output files instead of re-running inference.")
    parser.add_argument("--no-ui", action="store_true", help="Do not open awareness/warning UI; mainly for dry-run tests.")
    parser.add_argument("--backend", choices=["auto", "ollama", "placeholder"], default="auto")
    parser.add_argument("--model", default="gemma4:e2b")
    parser.add_argument("--timeout-sec", type=int, default=120)
    parser.add_argument("--retries", type=int, default=2)
    args = parser.parse_args()

    try:
        raise SystemExit(run_post_commit_decision(args))
    except Exception as exc:
        print(f"CommitWise Stage 2 failed: {exc}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
