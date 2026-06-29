from __future__ import annotations

import argparse
import hashlib
import random
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Any

THIS_DIR = Path(__file__).resolve().parent
ROOT_DIR = THIS_DIR.parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from common import BASELINE_DURATION_SEC, build_feature_template, capture_path, ensure_dirs, feature_path, load_schedule_map, write_json  # noqa: E402
from feature_extraction import extract_baseline_summary_from_raw  # noqa: E402
from runtime import Stage1RealtimeConfig, run_stage1_realtime_collection  # noqa: E402
from shared.code_context import build_stage1_task_context  # noqa: E402
from shared.json_templates import build_stage1_capture_template  # noqa: E402
from shared.keyboard_listener import KeyboardWindowTargets, MockKeyboardListener  # noqa: E402
from shared.vscode_launcher import launch_path  # noqa: E402
from shared.watch_adapter import MockWatchAdapter, WatchWindowTargets  # noqa: E402

TASK_DIFFICULTY = {
    "T01": 0.28,
    "T02": 0.42,
    "T03": 0.58,
    "T04": 0.35,
    "T05": 0.30,
    "T06": 0.64,
    "T07": 0.37,
    "T08": 0.54,
}

ARCHETYPES = ("steady", "compensating", "sensitive", "early_tired")


@dataclass(frozen=True)
class ParticipantProfile:
    participant_id: str
    archetype: str
    baseline_hr: float
    baseline_ikm: float
    baseline_hold: float
    baseline_bsr: float
    baseline_burst: float
    baseline_pbs: float
    fatigue_trait: float
    recovery_trait: float


def _stable_seed(*parts: str) -> int:
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big", signed=False)


def build_participant_profile(participant_id: str) -> ParticipantProfile:
    rng = random.Random(_stable_seed("stage1_profile", participant_id))
    archetype = ARCHETYPES[rng.randrange(len(ARCHETYPES))]
    baseline_hr = 67.0 + rng.uniform(0.0, 14.0)
    baseline_ikm = 155.0 + rng.uniform(-35.0, 65.0)
    baseline_hold = 78.0 + rng.uniform(-12.0, 26.0)
    baseline_bsr = 0.025 + rng.uniform(0.0, 0.07)
    baseline_burst = 1.0 + rng.uniform(0.0, 1.4)
    baseline_pbs = 25.0 + rng.uniform(20.0, 120.0)
    fatigue_trait = rng.uniform(0.75, 1.35)
    recovery_trait = rng.uniform(0.70, 1.20)
    return ParticipantProfile(
        participant_id=participant_id,
        archetype=archetype,
        baseline_hr=baseline_hr,
        baseline_ikm=baseline_ikm,
        baseline_hold=baseline_hold,
        baseline_bsr=baseline_bsr,
        baseline_burst=baseline_burst,
        baseline_pbs=baseline_pbs,
        fatigue_trait=fatigue_trait,
        recovery_trait=recovery_trait,
    )


def _session_shape(archetype: str) -> list[float]:
    if archetype == "steady":
        return [0.0, 0.2, 0.4, 0.7, 0.9, 1.1, 1.0, 0.8, 0.6]
    if archetype == "compensating":
        return [0.1, 0.2, 0.4, 0.8, 1.2, 1.4, 1.0, 0.7, 0.5]
    if archetype == "sensitive":
        return [0.2, 0.5, 0.9, 1.3, 1.8, 2.1, 1.9, 1.6, 1.2]
    return [1.0, 0.9, 1.0, 1.2, 1.4, 1.6, 1.4, 1.2, 1.0]


def _window_state(profile: ParticipantProfile, task_id: str, session_id: str, window_id: int, label_score: float) -> str:
    rng = random.Random(_stable_seed("stage1_state", profile.participant_id, session_id, task_id, str(window_id)))
    if label_score <= 3.0 and rng.random() < 0.08:
        return "REST_OFFTASK"
    if rng.random() < (0.12 if label_score > 6.0 else 0.18):
        return "WORK_THINKING"
    return "WORK_ACTIVE"


def _label_score(profile: ParticipantProfile, task_id: str, session_id: str, window_id: int) -> float:
    rng = random.Random(_stable_seed("stage1_label", profile.participant_id, session_id, task_id, str(window_id)))
    difficulty = TASK_DIFFICULTY.get(task_id, 0.4)
    session_index = int(session_id[1:])
    base = 1.2 + difficulty * 3.2 + (session_index - 1) * 0.08
    shape = _session_shape(profile.archetype)[window_id - 1]
    fatigue = base + shape * profile.fatigue_trait + rng.uniform(-0.6, 0.6)
    return round(max(1.0, min(9.0, fatigue)), 2)


def _event_count(window_state: str, ikm_ms: float) -> int:
    if window_state == "REST_OFFTASK":
        return 0
    if window_state == "WORK_THINKING":
        return max(4, min(28, int(round(18_000 / max(ikm_ms, 200.0)))))
    return max(90, min(240, int(round(34_000 / max(ikm_ms, 120.0)))))


def _build_window_targets(
    profile: ParticipantProfile,
    task_id: str,
    session_id: str,
    window_id: int,
    label_score: float,
    window_state: str,
) -> tuple[WatchWindowTargets, KeyboardWindowTargets]:
    rng = random.Random(_stable_seed("stage1_targets", profile.participant_id, session_id, task_id, str(window_id)))
    difficulty = TASK_DIFFICULTY.get(task_id, 0.4)
    load = (label_score - 1.0) / 8.0

    hr_mean = profile.baseline_hr + difficulty * 4.5 + load * 5.5 + rng.uniform(-1.0, 1.0)
    hr_std = 1.3 + difficulty * 1.7 + load * 1.2 + rng.uniform(-0.2, 0.2)
    ppg_amp = 14.0 + difficulty * 7.0 + load * 6.0 + rng.uniform(-1.5, 1.5)

    ikm = profile.baseline_ikm + difficulty * 35.0 + load * 85.0 + rng.uniform(-12.0, 18.0)
    if window_state == "WORK_THINKING":
        ikm += 110.0
    hold = profile.baseline_hold + load * 18.0 + rng.uniform(-6.0, 8.0)
    bsr = min(0.26, max(0.015, profile.baseline_bsr + difficulty * 0.025 + load * 0.08 + rng.uniform(-0.01, 0.015)))
    burst = min(4.0, max(1.0, profile.baseline_burst + difficulty * 0.5 + load * 1.0 + rng.uniform(-0.2, 0.3)))
    pbs = min(260.0, max(0.0, profile.baseline_pbs + difficulty * 30.0 + load * 70.0 + rng.uniform(-14.0, 16.0)))
    count = _event_count(window_state, ikm)

    return (
        WatchWindowTargets(
            hr_mean_bpm=round(hr_mean, 3),
            hr_std_bpm=round(max(hr_std, 0.8), 3),
            amplitude=round(max(ppg_amp, 8.0), 3),
            duration_sec=300,
            fs_hz=60,
        ),
        KeyboardWindowTargets(
            window_state=window_state,
            event_count=count,
            ikm_ms=round(max(ikm, 90.0), 3),
            hold_ms=round(max(hold, 35.0), 3),
            backspace_ratio=round(bsr, 4),
            backspace_burst_median=round(burst, 3),
            pre_backspace_slowing_ms=round(pbs, 3),
            duration_ms=300_000,
        ),
    )


def _build_baseline(profile: ParticipantProfile, participant_id: str, session_id: str) -> tuple[dict[str, float | None], dict[str, object]]:
    watch_adapter = MockWatchAdapter(_stable_seed("stage1_baseline_watch", participant_id, session_id))
    keyboard_listener = MockKeyboardListener(_stable_seed("stage1_baseline_keyboard", participant_id, session_id))
    baseline_watch = watch_adapter.sample_window(
        WatchWindowTargets(
            hr_mean_bpm=round(profile.baseline_hr, 3),
            hr_std_bpm=1.4,
            amplitude=12.5,
            duration_sec=BASELINE_DURATION_SEC,
            fs_hz=60,
        )
    )
    baseline_events = keyboard_listener.sample_window_events(
        KeyboardWindowTargets(
            window_state="WORK_ACTIVE",
            event_count=110,
            ikm_ms=round(profile.baseline_ikm, 3),
            hold_ms=round(profile.baseline_hold, 3),
            backspace_ratio=round(profile.baseline_bsr, 4),
            backspace_burst_median=round(profile.baseline_burst, 3),
            pre_backspace_slowing_ms=round(profile.baseline_pbs, 3),
            duration_ms=300_000,
        )
    )
    baseline_summary = extract_baseline_summary_from_raw(
        ppg_raw=baseline_watch["ppg_raw"],
        hr_bpm=baseline_watch["hr_bpm"],
        fs_hz=int(baseline_watch["fs_hz"]),
        events=baseline_events,
    )
    return baseline_summary, {"watch": baseline_watch, "events": baseline_events}


def _populate_capture_payload(participant_id: str, session_id: str, task_id: str) -> dict[str, Any]:
    profile = build_participant_profile(participant_id)
    capture_payload = build_stage1_capture_template(participant_id, session_id, task_id)
    baseline_summary, _ = _build_baseline(profile, participant_id, session_id)
    capture_payload["baseline"] = baseline_summary

    for index, window in enumerate(capture_payload["raw_windows"], start=1):
        label_score = _label_score(profile, task_id, session_id, index)
        window_state = _window_state(profile, task_id, session_id, index, label_score)
        watch_targets, keyboard_targets = _build_window_targets(profile, task_id, session_id, index, label_score, window_state)

        watch_adapter = MockWatchAdapter(_stable_seed("stage1_watch", participant_id, session_id, str(index)))
        keyboard_listener = MockKeyboardListener(_stable_seed("stage1_keyboard", participant_id, session_id, str(index)))
        watch_payload = watch_adapter.sample_window(watch_targets)
        events = keyboard_listener.sample_window_events(keyboard_targets)

        window["device_context"]["foreground_app"] = "Code.exe" if window_state != "REST_OFFTASK" else "Explorer.exe"
        window["device_context"]["window_state"] = window_state
        window["device_context"]["eligible_for_fatigue_model"] = window_state != "REST_OFFTASK"
        window["watch"] = watch_payload
        window["keyboard"] = {"event_count": len(events), "events": events}
        capture_payload["label_events"][index - 1]["label_score"] = label_score if window_state != "REST_OFFTASK" else None

    return capture_payload


def ensure_session(participant_id: str, session_id: str, force: bool = False, launch_vscode: bool = False) -> tuple[Path, Path, str, str]:
    schedule_map = load_schedule_map()
    key = (participant_id, session_id)
    if key not in schedule_map:
        raise SystemExit(f"No Stage 1 schedule row for {participant_id} / {session_id}.")

    row = schedule_map[key]
    task_id = row["task_id"]
    split = row["split"]
    capture_file = capture_path(participant_id, session_id)
    feature_file = feature_path(participant_id, session_id)

    if force or not capture_file.exists():
        write_json(capture_file, _populate_capture_payload(participant_id, session_id, task_id))
    if force or not feature_file.exists():
        write_json(feature_file, build_feature_template(participant_id, session_id, task_id))

    if launch_vscode:
        context = build_stage1_task_context(task_id)
        launch_path(context.baseline_repo_dir)
        launch_path(context.task_repo_dir)

    return capture_file, feature_file, task_id, split


def _resolve_selection_from_ui(
    schedule_map: dict[tuple[str, str], dict[str, str]],
    participant_id: str | None,
    session_id: str | None,
) -> tuple[str, str]:
    from ui.participant_session_form import show_participant_session_form

    selection = show_participant_session_form(
        schedule_map=schedule_map,
        initial_participant_id=participant_id,
        initial_session_id=session_id,
    )
    if selection is None:
        raise SystemExit("Stage 1 collection was cancelled from the participant/session form.")
    return selection.participant_id, selection.session_id


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Stage 1 collection flow.")
    parser.add_argument("--participant", help="Participant id such as P01")
    parser.add_argument("--session", help="Session id such as S01")
    parser.add_argument("--force", action="store_true", help="Overwrite existing capture.json and feature.json")
    parser.add_argument("--resume", action="store_true", help="Resume a partially collected capture.json in real-time mode")
    parser.add_argument("--launch-vscode", action="store_true", help="Attempt to open baseline_repo and the task repo in VS Code")
    parser.add_argument("--use-ui", action="store_true", help="Open the Stage 1 participant/session form instead of relying on CLI input")
    parser.add_argument("--demo-fatigue-popup", action="store_true", help="Show the Stage 1 fatigue popup UI and exit")
    parser.add_argument("--realtime", action="store_true", help="Run the real-time Stage 1 collection flow instead of placeholder generation")
    parser.add_argument("--baseline-seconds", type=int, default=BASELINE_DURATION_SEC, help="Baseline duration in seconds for real-time mode")
    parser.add_argument("--window-seconds", type=int, default=BASELINE_DURATION_SEC, help="Formal window duration in seconds for real-time mode")
    parser.add_argument("--max-windows", type=int, default=9, help="How many formal windows to collect in real-time mode")
    parser.add_argument("--keyboard-source", choices=("live", "mock"), default="live", help="Keyboard backend for real-time mode")
    parser.add_argument("--watch-source", choices=("mock",), default="mock", help="Watch backend for real-time mode")
    parser.add_argument("--auto-label", action="store_true", help="Auto-fill label_score in real-time mode instead of showing the popup")
    parser.add_argument("--default-label", type=float, default=5.0, help="Default 1.0-9.0 label used together with --auto-label")
    parser.add_argument("--extract-after", action="store_true", help="Write feature.json after real-time collection finishes")
    args = parser.parse_args()

    ensure_dirs()
    schedule_map = load_schedule_map()

    if args.demo_fatigue_popup:
        from ui.fatigue_popup import show_stage1_fatigue_popup

        result = show_stage1_fatigue_popup(window_id=1, start_min="0:00", end_min="0:05")
        print(result)
        return

    if args.use_ui:
        participant_id, session_id = _resolve_selection_from_ui(schedule_map, args.participant, args.session)
        args.participant = participant_id
        args.session = session_id
        args.launch_vscode = True

    if args.realtime:
        if not (args.participant and args.session):
            raise SystemExit("Real-time Stage 1 collection requires --participant and --session, or --use-ui.")
        key = (args.participant, args.session)
        if key not in schedule_map:
            raise SystemExit(f"No Stage 1 schedule row for {args.participant} / {args.session}.")

        row = schedule_map[key]
        result = run_stage1_realtime_collection(
            Stage1RealtimeConfig(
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
                auto_label=args.auto_label,
                default_label=args.default_label,
                extract_after=args.extract_after,
            )
        )
        print(f"Completed real-time Stage 1 collection for {args.participant}/{args.session}")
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
        )
        print(f"Collected mock Stage 1 data for {args.participant}/{args.session}")
        print(f"task_id={task_id} split={split}")
        print(f"capture={capture_file}")
        print(f"feature={feature_file}")
        return

    prepared = 0
    for participant_id, session_id in schedule_map:
        ensure_session(participant_id, session_id, args.force, False)
        prepared += 1
    print(f"Collected mock Stage 1 data for {prepared} sessions under {capture_path('P01', 'S01').parents[2]}")


if __name__ == "__main__":
    main()
