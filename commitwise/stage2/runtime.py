from __future__ import annotations

import sys
import time
from dataclasses import dataclass
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
ROOT_DIR = THIS_DIR.parent
STAGE1_DIR = ROOT_DIR / "stage1"
if str(STAGE1_DIR) not in sys.path:
    sys.path.insert(0, str(STAGE1_DIR))

from stage2.common import (
    BASELINE_DURATION_SEC,
    FORMAL_WINDOW_DURATION_SEC,
    FORMAL_WINDOW_TIMES,
    build_capture_template,
    build_stage2_ui_payload,
    capture_path,
    feature_path,
    llm_output_path,
    read_json,
    rollup_path,
    write_json,
)
from stage2.commit_hook import install_stage2_commit_hook
from stage2.feature_extraction import extract_feature_payload
from shared.code_context import build_stage1_task_context, load_task_text
from shared.keyboard_listener import KeyboardWindowTargets, LiveKeyboardRecorder, MockKeyboardListener, pynput_available
from shared.ui_dialogs import show_text_prompt
from shared.vscode_launcher import launch_path
from shared.watch_adapter import MockWatchAdapter, WatchWindowTargets
from shared.window_tracker import LiveWindowTracker, classify_stage1_window_state
from stage1.feature_extraction import extract_baseline_summary_from_raw, extract_keyboard_window_features


TASK_DIFFICULTY = {
    "T01": 0.28,
    "T02": 0.42,
    "T03": 0.58,
    "T04": 0.35,
    "T05": 0.30,
    "T06": 0.64,
    "T07": 0.37,
    "T08": 0.54,
    "T09": 0.47,
    "T10": 0.52,
}


@dataclass(frozen=True)
class Stage2RealtimeConfig:
    participant_id: str
    session_id: str
    task_id: str
    split: str
    force: bool = False
    resume: bool = False
    use_ui: bool = False
    launch_vscode: bool = False
    baseline_seconds: int = BASELINE_DURATION_SEC
    window_seconds: int = FORMAL_WINDOW_DURATION_SEC
    max_windows: int = len(FORMAL_WINDOW_TIMES)
    keyboard_source: str = "live"
    watch_source: str = "mock"
    extract_after: bool = False


@dataclass(frozen=True)
class Stage2RealtimeResult:
    capture_file: Path
    feature_file: Path | None
    task_id: str
    split: str
    collected_windows: int


def _paths(participant_id: str, session_id: str) -> tuple[Path, Path]:
    return capture_path(participant_id, session_id), feature_path(participant_id, session_id)


def _phase_banner(title: str) -> None:
    print(f"\n=== {title} ===")


def _wait_with_progress(duration_sec: int, phase_label: str) -> None:
    start = time.monotonic()
    last_notice: int | None = None
    while True:
        elapsed = time.monotonic() - start
        remaining = max(0.0, duration_sec - elapsed)
        whole_remaining = int(round(remaining))
        if whole_remaining != last_notice and (
            whole_remaining <= 5
            or whole_remaining in {10, 30, 60, 120, 180, 240}
            or duration_sec <= 15
        ):
            print(f"[{phase_label}] remaining={whole_remaining}s")
            last_notice = whole_remaining
        if remaining <= 0.0:
            break
        time.sleep(min(1.0, remaining))


def _show_prompt_if_needed(config: Stage2RealtimeConfig, title: str, heading: str, body: str) -> None:
    if not config.use_ui:
        safe_text = f"{heading}\n{body}\n".replace("\ufeff", "")
        sys.stdout.buffer.write(safe_text.encode("utf-8", errors="replace"))
        sys.stdout.buffer.write(b"\n")
        return
    if not show_text_prompt(title=title, heading=heading, body=body, confirm_text="Continue", cancel_text="Cancel"):
        raise SystemExit(f"Stage 2 collection was cancelled before '{heading}'.")


def _show_completion_message_if_needed(
    config: Stage2RealtimeConfig,
    message: str,
    stage2_ui_payload: dict[str, object] | None = None,
) -> None:
    if not config.use_ui:
        safe_text = message.replace("\ufeff", "")
        sys.stdout.buffer.write(safe_text.encode("utf-8", errors="replace"))
        sys.stdout.buffer.write(b"\n")
        return

    show_text_prompt(
        title="Stage 2 Collection Complete",
        heading="Collection complete",
        body=message
        + "\n\nCommitWise will run after the VS Code Commit action and append the final status trailers.",
        confirm_text="OK",
        cancel_text="Close",
    )


def _build_mock_keyboard_targets(
    duration_sec: int,
    window_id: int,
    baseline: dict[str, float | None] | None = None,
    window_state_hint: str = "WORK_ACTIVE",
) -> KeyboardWindowTargets:
    baseline = baseline or {}
    baseline_ikb = float(baseline.get("IKB") or 190.0)
    baseline_bsb = float(baseline.get("BSB") or 0.05)
    baseline_pbb = float(baseline.get("PBB") or 85.0)
    base_event_count = 16 if window_state_hint == "WORK_THINKING" else 150 + window_id * 4
    event_count = max(1 if window_state_hint != "REST_OFFTASK" else 0, int(round(base_event_count * (duration_sec / 300.0))))
    if window_state_hint == "REST_OFFTASK":
        event_count = 0
    return KeyboardWindowTargets(
        window_state=window_state_hint,
        event_count=event_count,
        ikm_ms=baseline_ikb + (20.0 if window_state_hint == "WORK_THINKING" else 0.0) + window_id * 4.0,
        hold_ms=91.0,
        backspace_ratio=min(0.18, baseline_bsb + 0.008 * max(window_id - 1, 0)),
        backspace_burst_median=1.0 if window_state_hint == "WORK_THINKING" else 2.0,
        pre_backspace_slowing_ms=baseline_pbb + window_id * 7.0,
        duration_ms=duration_sec * 1000,
    )


def _sample_keyboard_segment(
    config: Stage2RealtimeConfig,
    live_recorder: LiveKeyboardRecorder | None,
    mock_listener: MockKeyboardListener | None,
    duration_sec: int,
    window_id: int,
    baseline: dict[str, float | None] | None = None,
    mock_state_hint: str = "WORK_ACTIVE",
) -> list[dict[str, int | str]]:
    if config.keyboard_source == "live":
        if live_recorder is None:
            raise RuntimeError("Live keyboard recorder is not initialized.")
        live_recorder.begin_segment()
        _wait_with_progress(duration_sec, f"window-{window_id}")
        return live_recorder.end_segment()

    if mock_listener is None:
        raise RuntimeError("Mock keyboard listener is not initialized.")
    _wait_with_progress(duration_sec, f"window-{window_id}")
    return mock_listener.sample_window_events(
        _build_mock_keyboard_targets(
            duration_sec=duration_sec,
            window_id=window_id,
            baseline=baseline,
            window_state_hint=mock_state_hint,
        )
    )


def _baseline_watch_payload(events: list[dict[str, int | str]], duration_sec: int) -> dict[str, object]:
    keyboard_features = extract_keyboard_window_features(events, {}, "WORK_ACTIVE")
    ikm = float(keyboard_features.get("IKM") or 190.0)
    event_count = len(events)
    event_rate = event_count / max(duration_sec, 1)
    hr_mean = 66.0 + max(0.0, (220.0 - min(ikm, 220.0)) / 18.0) + min(4.5, event_rate * 0.8)
    hr_std = 1.3 + min(1.4, event_rate * 0.12)
    amplitude = 11.5 + min(5.0, event_rate * 0.9)
    adapter = MockWatchAdapter(int(time.time() * 1000) & 0xFFFFFFFF)
    return adapter.sample_window(
        WatchWindowTargets(
            hr_mean_bpm=round(hr_mean, 3),
            hr_std_bpm=round(hr_std, 3),
            amplitude=round(amplitude, 3),
            duration_sec=duration_sec,
            fs_hz=60,
        )
    )


def _formal_watch_payload(
    events: list[dict[str, int | str]],
    duration_sec: int,
    window_id: int,
    window_state: str,
    baseline: dict[str, float | None],
    task_id: str,
) -> dict[str, object]:
    keyboard_features = extract_keyboard_window_features(events, baseline, window_state)
    baseline_hr = float(baseline.get("HRB") or 72.0)
    ikm = float(keyboard_features.get("IKM") or baseline.get("IKB") or 190.0)
    bsr = float(keyboard_features.get("BSR") or baseline.get("BSB") or 0.05)
    event_rate = len(events) / max(duration_sec, 1)
    task_difficulty = TASK_DIFFICULTY.get(task_id, 0.45)

    activity_bonus = max(-1.8, min(5.5, (210.0 - min(ikm, 260.0)) / 26.0 + event_rate * 0.45 + bsr * 8.0))
    if window_state == "WORK_THINKING":
        activity_bonus -= 0.7
    if window_state == "REST_OFFTASK":
        activity_bonus -= 2.2

    hr_mean = baseline_hr + task_difficulty * 2.4 + activity_bonus + (window_id - 1) * 0.16
    hr_std = 1.2 + task_difficulty * 1.15 + max(0.0, activity_bonus) * 0.2
    amplitude = 10.5 + task_difficulty * 4.0 + max(0.0, activity_bonus) * 1.4

    adapter = MockWatchAdapter((window_id * 100003 + int(time.time() * 1000)) & 0xFFFFFFFF)
    return adapter.sample_window(
        WatchWindowTargets(
            hr_mean_bpm=round(max(50.0, hr_mean), 3),
            hr_std_bpm=round(max(0.8, hr_std), 3),
            amplitude=round(max(8.0, amplitude), 3),
            duration_sec=duration_sec,
            fs_hz=60,
        )
    )


def _write_capture(capture_file: Path, payload: dict[str, object]) -> None:
    write_json(capture_file, payload)
    print(f"Wrote {capture_file}")


def _baseline_complete(payload: dict[str, object]) -> bool:
    baseline = payload.get("baseline", {})
    return isinstance(baseline, dict) and all(baseline.get(field_name) is not None for field_name in ("HRB", "PRB", "IKB", "BSB", "PBB"))


def _window_is_complete(payload: dict[str, object], window_id: int) -> bool:
    raw_windows = payload.get("raw_windows", [])
    if not isinstance(raw_windows, list) or window_id < 1 or window_id > len(raw_windows):
        return False

    raw_window = raw_windows[window_id - 1]
    device_context = raw_window.get("device_context", {})
    watch = raw_window.get("watch", {})
    keyboard = raw_window.get("keyboard", {})
    return (
        device_context.get("window_state") is not None
        and device_context.get("eligible_for_fatigue_model") is not None
        and bool(watch.get("ppg_raw"))
        and bool(watch.get("hr_bpm"))
        and keyboard.get("event_count") is not None
    )


def _completed_window_count(payload: dict[str, object], limit: int) -> int:
    return sum(1 for window_id, _, _ in FORMAL_WINDOW_TIMES[:limit] if _window_is_complete(payload, window_id))


def _load_or_init_payload(config: Stage2RealtimeConfig, capture_file: Path) -> tuple[dict[str, object], bool]:
    if capture_file.exists():
        if config.force:
            payload = build_capture_template(config.participant_id, config.session_id, config.task_id)
            _write_capture(capture_file, payload)
            return payload, False
        if config.resume:
            return read_json(capture_file), True
        raise SystemExit(f"capture.json already exists: {capture_file}. Use --force to overwrite or --resume to continue.")

    payload = build_capture_template(config.participant_id, config.session_id, config.task_id)
    _write_capture(capture_file, payload)
    return payload, False


def _prepare_keyboard_backend(config: Stage2RealtimeConfig) -> tuple[LiveKeyboardRecorder | None, MockKeyboardListener | None]:
    if config.keyboard_source == "live":
        if not pynput_available():
            raise SystemExit("Live keyboard capture requires pynput. Install it or use --keyboard-source mock.")
        recorder = LiveKeyboardRecorder()
        recorder.start()
        return recorder, None
    return None, MockKeyboardListener(seed=int(time.time()) & 0xFFFFFFFF)


def _launch_if_requested(config: Stage2RealtimeConfig, path: Path) -> None:
    if not config.launch_vscode:
        return
    launch_result = launch_path(path)
    print(f"launch_vscode path={launch_result['path']} launched={launch_result['launched']} reason={launch_result['reason']}")


def _session_prompt_body(config: Stage2RealtimeConfig) -> str:
    context = build_stage1_task_context(config.task_id)
    task_text = (load_task_text(context.task_card_path) or load_task_text(context.task_readme_path) or "").replace("\ufeff", "")
    lines = [
        f"participant_id: {config.participant_id}",
        f"session_id: {config.session_id}",
        f"task_id: {config.task_id}",
        f"split: {config.split}",
        "",
        "Flow: 5-minute baseline -> 9 formal 5-minute windows.",
        "Stage 2 does not collect subjective ROF labels. It records only watch data, keyboard data, and window state.",
        "",
        f"baseline_repo: {context.baseline_repo_dir}",
        f"task_repo: {context.task_repo_dir}",
    ]
    if task_text:
        lines.extend(["", "Task description:", task_text.strip()])
    return "\n".join(lines)


def run_stage2_realtime_collection(config: Stage2RealtimeConfig) -> Stage2RealtimeResult:
    if config.watch_source != "mock":
        raise SystemExit("The current Stage 2 runtime only supports --watch-source mock.")

    capture_file, feature_file = _paths(config.participant_id, config.session_id)
    payload, resumed = _load_or_init_payload(config, capture_file)

    context = build_stage1_task_context(config.task_id)
    if config.launch_vscode:
        hook_result = install_stage2_commit_hook(
            context.task_repo_dir,
            config.participant_id,
            config.session_id,
            config.task_id,
        )
        print(
            "commit_hook "
            f"installed={hook_result['installed']} "
            f"reason={hook_result['reason']} "
            f"task_repo={hook_result['task_repo_dir']}"
        )
    live_recorder, mock_listener = _prepare_keyboard_backend(config)
    tracker = LiveWindowTracker(sample_interval_sec=1.0)
    tracker.start()

    try:
        _show_prompt_if_needed(
            config,
            title="Stage 2 Collection Setup",
            heading="Confirm Stage 2 collection",
            body=_session_prompt_body(config) + ("\n\nAn existing capture.json was found. This run will continue from the unfinished part." if resumed else ""),
        )

        if _baseline_complete(payload):
            print("Baseline already exists in capture.json. Skipping baseline acquisition.")
        else:
            _phase_banner("Baseline")
            _launch_if_requested(config, context.baseline_repo_dir)
            print(f"Starting baseline for {config.baseline_seconds} seconds.")
            tracker.begin_segment()
            baseline_events = _sample_keyboard_segment(
                config=config,
                live_recorder=live_recorder,
                mock_listener=mock_listener,
                duration_sec=config.baseline_seconds,
                window_id=0,
                baseline=None,
                mock_state_hint="WORK_ACTIVE",
            )
            baseline_activity = tracker.end_segment()
            print(
                "Baseline segment complete "
                f"(foreground_app={baseline_activity.foreground_app}, samples={baseline_activity.sample_count}, events={len(baseline_events)})."
            )
            baseline_watch = _baseline_watch_payload(baseline_events, config.baseline_seconds)
            payload["baseline"] = extract_baseline_summary_from_raw(
                ppg_raw=baseline_watch["ppg_raw"],
                hr_bpm=baseline_watch["hr_bpm"],
                fs_hz=int(baseline_watch["fs_hz"]),
                events=baseline_events,
            )
            _write_capture(capture_file, payload)

        _show_prompt_if_needed(
            config,
            title="Stage 2 Formal Task",
            heading="Confirm the formal task collection",
            body=(
                f"Baseline is complete. The formal task {config.task_id} will start next.\n\n"
                "The formal task contains 9 windows, each 5 minutes long.\n"
                "Stage 2 does not collect subjective fatigue labels. The program will incrementally write capture.json after each window."
            ),
        )
        _launch_if_requested(config, context.task_repo_dir)

        collected_windows = 0
        for window_id, start_min, end_min in FORMAL_WINDOW_TIMES[: config.max_windows]:
            if _window_is_complete(payload, window_id):
                print(f"Window {window_id} already complete in capture.json. Skipping.")
                continue
            _phase_banner(f"Formal window {window_id} ({start_min}-{end_min})")
            tracker.begin_segment()
            events = _sample_keyboard_segment(
                config=config,
                live_recorder=live_recorder,
                mock_listener=mock_listener,
                duration_sec=config.window_seconds,
                window_id=window_id,
                baseline=payload["baseline"],
                mock_state_hint="WORK_ACTIVE" if window_id % 4 else "WORK_THINKING",
            )
            activity_summary = tracker.end_segment()
            window_state = classify_stage1_window_state(activity_summary, len(events))
            eligible = window_state != "REST_OFFTASK"
            watch_payload = _formal_watch_payload(
                events=events,
                duration_sec=config.window_seconds,
                window_id=window_id,
                window_state=window_state,
                baseline=payload["baseline"],
                task_id=config.task_id,
            )

            window_payload = payload["raw_windows"][window_id - 1]
            window_payload["device_context"]["foreground_app"] = activity_summary.foreground_app
            window_payload["device_context"]["window_state"] = window_state
            window_payload["device_context"]["eligible_for_fatigue_model"] = eligible
            window_payload["watch"] = watch_payload
            window_payload["keyboard"]["event_count"] = len(events)
            window_payload["keyboard"]["events"] = events
            _write_capture(capture_file, payload)
            collected_windows += 1
            print(
                "Window complete "
                f"(window_id={window_id}, state={window_state}, eligible={eligible}, "
                f"foreground_app={activity_summary.foreground_app}, events={len(events)})."
            )

        if isinstance(payload.get("session_context"), dict):
            payload["session_context"]["work_clock"] = time.strftime("%H:%M")
            _write_capture(capture_file, payload)

        feature_result: Path | None = None
        if config.extract_after:
            write_json(feature_file, extract_feature_payload(payload))
            print(f"Wrote {feature_file}")
            feature_result = feature_file

        total_completed = _completed_window_count(payload, config.max_windows)
        stage2_ui_payload = None
        llm_file = llm_output_path(config.participant_id, config.session_id)
        rollup_file = rollup_path(config.participant_id, config.session_id)
        if llm_file.exists() and rollup_file.exists():
            try:
                stage2_ui_payload = build_stage2_ui_payload(
                    config.participant_id,
                    config.session_id,
                    config.task_id,
                    read_json(llm_file),
                    read_json(rollup_file),
                )
            except Exception:
                stage2_ui_payload = None

        _show_completion_message_if_needed(
            config,
            "\n".join(
                [
                    "Stage 2 collection is complete.",
                    "",
                    f"participant_id: {config.participant_id}",
                    f"session_id: {config.session_id}",
                    f"task_id: {config.task_id}",
                    f"completed windows: {total_completed}/{config.max_windows}",
                    f"capture: {capture_file}",
                    *([f"feature: {feature_result}"] if feature_result is not None else []),
                ]
            ),
            stage2_ui_payload=stage2_ui_payload,
        )

        return Stage2RealtimeResult(
            capture_file=capture_file,
            feature_file=feature_result,
            task_id=config.task_id,
            split=config.split,
            collected_windows=collected_windows,
        )
    finally:
        tracker.stop()
        if live_recorder is not None:
            live_recorder.stop()
