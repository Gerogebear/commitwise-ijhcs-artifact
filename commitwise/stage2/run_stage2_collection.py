from __future__ import annotations

import argparse
from pathlib import Path
import sys
import time
from typing import Any

THIS_DIR = Path(__file__).resolve().parent
ROOT_DIR = THIS_DIR.parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from stage2.common import (  # noqa: E402
    BASELINE_DURATION_SEC,
    build_all_stage2_templates,
    capture_path,
    ensure_dirs,
    feature_path,
    load_schedule_map,
    write_json,
)
from stage2.commit_hook import install_stage2_commit_hook  # noqa: E402
from stage2.runtime import Stage2RealtimeConfig, run_stage2_realtime_collection  # noqa: E402
from shared.code_context import build_stage1_task_context  # noqa: E402
from shared.vscode_launcher import launch_path  # noqa: E402


def ensure_session(
    participant_id: str,
    session_id: str,
    force: bool = False,
    launch_vscode: bool = False,
    session_context: dict[str, Any] | None = None,
) -> tuple[Path, Path, str, str]:
    schedule_map = load_schedule_map()
    key = (participant_id, session_id)
    if key not in schedule_map:
        raise SystemExit(f"No Stage 2 schedule row for {participant_id} / {session_id}.")

    row = schedule_map[key]
    task_id = row["task_id"]
    split = row["split"]
    session_root = capture_path(participant_id, session_id).parent
    session_root.mkdir(parents=True, exist_ok=True)

    templates = build_all_stage2_templates(participant_id, session_id, task_id)
    if session_context:
        capture_payload = templates["capture.json"]
        capture_payload["session_context"].update(session_context)
        templates["capture.json"] = capture_payload
    for file_name, payload in templates.items():
        target_path = session_root / file_name
        if force or not target_path.exists():
            write_json(target_path, payload)

    if launch_vscode:
        context = build_stage1_task_context(task_id)
        hook_result = install_stage2_commit_hook(context.task_repo_dir, participant_id, session_id, task_id)
        print(
            "commit_hook "
            f"installed={hook_result['installed']} "
            f"reason={hook_result['reason']} "
            f"task_repo={hook_result['task_repo_dir']}"
        )
        launch_path(context.baseline_repo_dir)
        launch_path(context.task_repo_dir)

    return capture_path(participant_id, session_id), feature_path(participant_id, session_id), task_id, split


def _resolve_selection_from_ui(
    schedule_map: dict[tuple[str, str], dict[str, str]],
    participant_id: str | None,
    session_id: str | None,
) -> tuple[str, str, int | None, str | None, str | None]:
    from ui.participant_session_form import show_stage2_session_form

    selection = show_stage2_session_form(
        schedule_map=schedule_map,
        initial_participant_id=participant_id,
        initial_session_id=session_id,
    )
    if selection is None:
        raise SystemExit("Stage 2 collection was cancelled from the participant/session form.")
    return (
        selection.participant_id,
        selection.session_id,
        selection.sleep_last_night_min,
        selection.work_place,
        selection.work_clock,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Stage 2 collection flow.")
    parser.add_argument("--participant", help="Participant id such as P01")
    parser.add_argument("--session", help="Session id such as S01")
    parser.add_argument("--force", action="store_true", help="Overwrite existing stage2 session files")
    parser.add_argument("--resume", action="store_true", help="Resume a partially collected capture.json in real-time mode")
    parser.add_argument("--launch-vscode", action="store_true", help="Attempt to open baseline_repo and task repo in VS Code")
    parser.add_argument("--use-ui", action="store_true", help="Open the participant/session form instead of relying on CLI input")
    parser.add_argument("--realtime", action="store_true", help="Run the real-time Stage 2 collection flow instead of placeholder generation")
    parser.add_argument("--baseline-seconds", type=int, default=BASELINE_DURATION_SEC, help="Baseline duration in seconds for real-time mode")
    parser.add_argument("--window-seconds", type=int, default=BASELINE_DURATION_SEC, help="Formal window duration in seconds for real-time mode")
    parser.add_argument("--max-windows", type=int, default=9, help="How many formal windows to collect in real-time mode")
    parser.add_argument("--keyboard-source", choices=("live", "mock"), default="live", help="Keyboard backend for real-time mode")
    parser.add_argument("--watch-source", choices=("mock",), default="mock", help="Watch backend for real-time mode")
    parser.add_argument("--extract-after", action="store_true", help="Write feature.json after real-time collection finishes")
    args = parser.parse_args()

    ensure_dirs()
    schedule_map = load_schedule_map()

    if args.use_ui:
        participant_id, session_id, sleep_last_night_min, work_place, work_clock = _resolve_selection_from_ui(schedule_map, args.participant, args.session)
        args.participant = participant_id
        args.session = session_id
        args.launch_vscode = True
        args._session_context = {
            "sleep_last_night_min": sleep_last_night_min,
            "work_place": work_place,
            "work_clock": work_clock or time.strftime("%H:%M"),
        }
    else:
        args._session_context = None

    if args.realtime:
        if not (args.participant and args.session):
            raise SystemExit("Real-time Stage 2 collection requires --participant and --session, or --use-ui.")
        key = (args.participant, args.session)
        if key not in schedule_map:
            raise SystemExit(f"No Stage 2 schedule row for {args.participant} / {args.session}.")

        row = schedule_map[key]
        ensure_session(
            args.participant,
            args.session,
            force=args.force,
            launch_vscode=False,
            session_context=args._session_context,
        )
        result = run_stage2_realtime_collection(
            Stage2RealtimeConfig(
                participant_id=args.participant,
                session_id=args.session,
                task_id=row["task_id"],
                split=row["split"],
                force=args.force,
                resume=args.resume,
                use_ui=args.use_ui,
                launch_vscode=args.launch_vscode,
                baseline_seconds=args.baseline_seconds,
                window_seconds=args.window_seconds,
                max_windows=args.max_windows,
                keyboard_source=args.keyboard_source,
                watch_source=args.watch_source,
                extract_after=args.extract_after,
            )
        )
        print(f"Completed real-time Stage 2 collection for {args.participant}/{args.session}")
        print(f"task_id={result.task_id} split={result.split}")
        print(f"capture={result.capture_file}")
        if result.feature_file is not None:
            print(f"feature={result.feature_file}")
        print(f"collected_windows={result.collected_windows}")
        return

    if args.participant and args.session:
        capture_file, feature_file, task_id, split = ensure_session(
            args.participant,
            args.session,
            args.force,
            args.launch_vscode,
            args._session_context,
        )
        print(f"Prepared Stage 2 session templates for {args.participant}/{args.session}")
        print(f"task_id={task_id} split={split}")
        print(f"capture={capture_file}")
        print(f"feature={feature_file}")
        return

    prepared = 0
    for participant_id, session_id in schedule_map:
        ensure_session(participant_id, session_id, args.force, False)
        prepared += 1
    print(f"Prepared Stage 2 session templates for {prepared} sessions under {capture_path('P01', 'S01').parents[2]}")


if __name__ == "__main__":
    main()
