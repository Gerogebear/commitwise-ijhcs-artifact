from __future__ import annotations

import argparse
import random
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
    action_from_labels,
    build_stage2_ui_payload,
    iter_schedule_sessions,
    llm_output_path,
    read_json,
    rollup_path,
)


def _valid_payload(participant_id: str, session_id: str, task_id: str) -> dict[str, Any] | None:
    rollup_file = rollup_path(participant_id, session_id)
    llm_file = llm_output_path(participant_id, session_id)
    if not (rollup_file.exists() and llm_file.exists()):
        return None

    payload = build_stage2_ui_payload(
        participant_id,
        session_id,
        task_id,
        read_json(llm_file),
        read_json(rollup_file),
    )
    final_display = payload.get("final_display", {})
    if isinstance(final_display, dict):
        final_display["action_label"] = action_from_labels(
            str(final_display.get("fatigue_label")),
            str(final_display.get("code_risk")),
        )
    return payload


def _payload_action(payload: dict[str, Any]) -> str:
    final_display = payload.get("final_display", {})
    if isinstance(final_display, dict):
        action_label = final_display.get("action_label")
        if isinstance(action_label, str) and action_label in ACTION_MENU:
            return action_label
    return "PASSIVE_STATUS_TAG"


def _find_exact(participant_id: str, session_id: str) -> tuple[str, str, str, dict[str, Any]]:
    for row, _ in iter_schedule_sessions():
        if row["participant_id"] != participant_id or row["session_id"] != session_id:
            continue
        payload = _valid_payload(participant_id, session_id, row["task_id"])
        if payload is None:
            raise SystemExit(f"Missing rollup.json or llm_output.json for {participant_id} / {session_id}.")
        return participant_id, session_id, row["task_id"], payload
    raise SystemExit(f"No Stage 2 schedule row for {participant_id} / {session_id}.")


def _random_candidate(action_filter: str | None, seed: int | None) -> tuple[str, str, str, dict[str, Any]]:
    rng = random.Random(seed)
    candidates: list[tuple[str, str, str, dict[str, Any]]] = []
    for row, _ in iter_schedule_sessions():
        participant_id = row["participant_id"]
        session_id = row["session_id"]
        task_id = row["task_id"]
        payload = _valid_payload(participant_id, session_id, task_id)
        if payload is None:
            continue
        if action_filter and _payload_action(payload) != action_filter:
            continue
        candidates.append((participant_id, session_id, task_id, payload))

    if not candidates:
        suffix = f" with action {action_filter}" if action_filter else ""
        raise SystemExit(f"No Stage 2 popup candidates found{suffix}.")
    return rng.choice(candidates)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Open a Stage 2 post-commit popup from existing rollup.json and llm_output.json."
    )
    parser.add_argument("--participant", help="Participant id such as P05.")
    parser.add_argument("--session", help="Session id such as S06.")
    parser.add_argument("--random", action="store_true", help="Randomly choose a valid Stage 2 sample.")
    parser.add_argument("--action", choices=ACTION_MENU, help="Optional action filter for --random.")
    parser.add_argument("--seed", type=int, help="Optional random seed for --random.")
    args = parser.parse_args()

    if args.random:
        participant_id, session_id, task_id, payload = _random_candidate(args.action, args.seed)
    else:
        if args.action:
            raise SystemExit("--action is only supported with --random.")
        if not (args.participant and args.session):
            raise SystemExit("Pass --participant and --session, or use --random.")
        participant_id, session_id, task_id, payload = _find_exact(args.participant, args.session)

    action_label = _payload_action(payload)
    print(f"Opening Stage 2 popup: {participant_id} / {session_id} / {task_id} / {action_label}")

    from ui.post_commit_form import show_post_commit_form

    show_post_commit_form(
        participant_id,
        session_id,
        task_id,
        payload,
        confirm_text="Close",
        cancel_text="Close",
    )


if __name__ == "__main__":
    main()
