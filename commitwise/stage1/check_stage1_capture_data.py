from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
import sys
from typing import Any

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from common import (  # noqa: E402
    ELIGIBLE_STATES,
    FORMAL_WINDOW_TIMES,
    WINDOW_STATES,
    capture_path,
    iter_schedule_sessions,
    read_json,
)

BASELINE_FIELDS = ("HRB", "PRB", "IKB", "BSB", "PBB")
WATCH_FIELDS = ("fs_hz", "ppg_raw", "hr_bpm")
KEYBOARD_EVENT_FIELDS = ("event_index", "key_class", "press_ms", "release_ms")
LABEL_MIN = 1.0
LABEL_MAX = 9.0


@dataclass(frozen=True)
class Finding:
    severity: str
    session: str
    location: str
    message: str


@dataclass
class SessionSummary:
    participant_id: str
    session_id: str
    task_id: str | None
    capture_file: str
    exists: bool
    baseline_complete: bool = False
    completed_windows: int = 0
    trainable_windows: int = 0
    rest_offtask_windows: int = 0
    warnings: int = 0
    errors: int = 0


def _session_key(participant_id: str, session_id: str) -> str:
    return f"{participant_id}/{session_id}"


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _add(
    findings: list[Finding],
    severity: str,
    session: str,
    location: str,
    message: str,
) -> None:
    findings.append(Finding(severity=severity, session=session, location=location, message=message))


def _check_number(
    findings: list[Finding],
    session: str,
    location: str,
    value: object,
    *,
    required: bool = True,
) -> bool:
    if value is None:
        if required:
            _add(findings, "ERROR", session, location, "Missing numeric value.")
        return False
    if not _is_number(value):
        _add(findings, "ERROR", session, location, f"Expected number, got {type(value).__name__}.")
        return False
    return True


def _check_label_score(findings: list[Finding], session: str, location: str, value: object, *, required: bool) -> bool:
    if value is None:
        if required:
            _add(findings, "ERROR", session, location, "Missing label_score for a trainable window.")
        return False
    if not _is_number(value):
        _add(findings, "ERROR", session, location, f"label_score must be a number, got {type(value).__name__}.")
        return False
    numeric_value = float(value)
    if numeric_value < LABEL_MIN or numeric_value > LABEL_MAX:
        _add(findings, "ERROR", session, location, "label_score must be in 1.0..9.0.")
        return False
    return True


def _check_numeric_list(
    findings: list[Finding],
    session: str,
    location: str,
    value: object,
    *,
    required_non_empty: bool,
) -> int:
    if not isinstance(value, list):
        _add(findings, "ERROR", session, location, f"Expected list, got {type(value).__name__}.")
        return 0
    if required_non_empty and not value:
        _add(findings, "ERROR", session, location, "List is empty.")
        return 0
    bad_index = next((index for index, item in enumerate(value) if not _is_number(item)), None)
    if bad_index is not None:
        _add(findings, "ERROR", session, f"{location}[{bad_index}]", "Expected numeric sample.")
    return len(value)


def _check_keyboard_events(
    findings: list[Finding],
    session: str,
    location: str,
    keyboard_payload: object,
    *,
    required_complete: bool,
) -> int:
    if not isinstance(keyboard_payload, dict):
        _add(findings, "ERROR", session, location, f"Expected object, got {type(keyboard_payload).__name__}.")
        return 0

    event_count = keyboard_payload.get("event_count")
    events = keyboard_payload.get("events")
    if not isinstance(event_count, int) or isinstance(event_count, bool) or event_count < 0:
        _add(findings, "ERROR", session, f"{location}.event_count", "Expected non-negative integer.")
        event_count = 0
    if not isinstance(events, list):
        _add(findings, "ERROR", session, f"{location}.events", f"Expected list, got {type(events).__name__}.")
        return 0
    if required_complete and event_count != len(events):
        _add(findings, "ERROR", session, location, "event_count does not match len(events).")

    for index, event in enumerate(events, start=1):
        event_location = f"{location}.events[{index}]"
        if not isinstance(event, dict):
            _add(findings, "ERROR", session, event_location, f"Expected object, got {type(event).__name__}.")
            continue
        for field in KEYBOARD_EVENT_FIELDS:
            if field not in event:
                _add(findings, "ERROR", session, f"{event_location}.{field}", "Missing field.")
        event_index = event.get("event_index")
        if event_index != index:
            _add(findings, "WARN", session, f"{event_location}.event_index", f"Expected {index}, got {event_index}.")
        press_ms = event.get("press_ms")
        release_ms = event.get("release_ms")
        if _is_number(press_ms) and _is_number(release_ms):
            if float(release_ms) < float(press_ms):
                _add(findings, "ERROR", session, event_location, "release_ms is earlier than press_ms.")
        else:
            _add(findings, "ERROR", session, event_location, "press_ms and release_ms must be numeric.")

    return len(events)


def _check_capture_payload(
    payload: dict[str, Any],
    capture_file: Path,
    participant_id: str,
    session_id: str,
    expected_task_id: str | None,
) -> tuple[SessionSummary, list[Finding]]:
    session = _session_key(participant_id, session_id)
    findings: list[Finding] = []
    summary = SessionSummary(
        participant_id=participant_id,
        session_id=session_id,
        task_id=str(payload.get("task_id")) if payload.get("task_id") is not None else None,
        capture_file=str(capture_file),
        exists=True,
    )

    if payload.get("stage") != "stage1":
        _add(findings, "ERROR", session, "stage", 'Expected "stage1".')
    if payload.get("participant_id") != participant_id:
        _add(findings, "ERROR", session, "participant_id", f"Expected {participant_id}.")
    if payload.get("session_id") != session_id:
        _add(findings, "ERROR", session, "session_id", f"Expected {session_id}.")
    if expected_task_id is not None and payload.get("task_id") != expected_task_id:
        _add(findings, "ERROR", session, "task_id", f"Expected {expected_task_id}.")

    baseline = payload.get("baseline")
    if not isinstance(baseline, dict):
        _add(findings, "ERROR", session, "baseline", f"Expected object, got {type(baseline).__name__}.")
    else:
        summary.baseline_complete = all(baseline.get(field) is not None for field in BASELINE_FIELDS)
        for field in BASELINE_FIELDS:
            _check_number(findings, session, f"baseline.{field}", baseline.get(field), required=True)

    label_events = payload.get("label_events")
    if not isinstance(label_events, list):
        _add(findings, "ERROR", session, "label_events", f"Expected list, got {type(label_events).__name__}.")
        label_events_by_id: dict[int, object] = {}
    else:
        if len(label_events) != len(FORMAL_WINDOW_TIMES):
            _add(findings, "ERROR", session, "label_events", f"Expected 9 items, got {len(label_events)}.")
        label_events_by_id = {}
        for index, item in enumerate(label_events, start=1):
            if not isinstance(item, dict):
                _add(findings, "ERROR", session, f"label_events[{index}]", f"Expected object, got {type(item).__name__}.")
                continue
            window_id = item.get("window_id")
            if window_id != index:
                _add(findings, "ERROR", session, f"label_events[{index}].window_id", f"Expected {index}, got {window_id}.")
            if isinstance(window_id, int):
                label_events_by_id[window_id] = item.get("label_score")

    raw_windows = payload.get("raw_windows")
    if not isinstance(raw_windows, list):
        _add(findings, "ERROR", session, "raw_windows", f"Expected list, got {type(raw_windows).__name__}.")
    else:
        if len(raw_windows) != len(FORMAL_WINDOW_TIMES):
            _add(findings, "ERROR", session, "raw_windows", f"Expected 9 items, got {len(raw_windows)}.")
        for expected_index, (expected_window_id, expected_start, expected_end) in enumerate(FORMAL_WINDOW_TIMES, start=1):
            if expected_index > len(raw_windows):
                continue
            window = raw_windows[expected_index - 1]
            location = f"raw_windows[{expected_index}]"
            if not isinstance(window, dict):
                _add(findings, "ERROR", session, location, f"Expected object, got {type(window).__name__}.")
                continue

            if window.get("window_id") != expected_window_id:
                _add(findings, "ERROR", session, f"{location}.window_id", f"Expected {expected_window_id}.")
            if window.get("start_min") != expected_start:
                _add(findings, "WARN", session, f"{location}.start_min", f"Expected {expected_start}.")
            if window.get("end_min") != expected_end:
                _add(findings, "WARN", session, f"{location}.end_min", f"Expected {expected_end}.")

            device_context = window.get("device_context")
            if not isinstance(device_context, dict):
                _add(findings, "ERROR", session, f"{location}.device_context", f"Expected object, got {type(device_context).__name__}.")
                window_state = None
                eligible = None
            else:
                window_state = device_context.get("window_state")
                eligible = device_context.get("eligible_for_fatigue_model")
                if window_state not in WINDOW_STATES:
                    _add(findings, "ERROR", session, f"{location}.device_context.window_state", f"Invalid window_state: {window_state}.")
                if eligible is not None and not isinstance(eligible, bool):
                    _add(findings, "ERROR", session, f"{location}.device_context.eligible_for_fatigue_model", "Expected bool/null.")
                if window_state in WINDOW_STATES and isinstance(eligible, bool):
                    expected_eligible = window_state in ELIGIBLE_STATES
                    if eligible != expected_eligible:
                        _add(findings, "WARN", session, f"{location}.device_context", "eligible_for_fatigue_model does not match window_state.")

            trainable = window_state in ELIGIBLE_STATES and eligible is True
            if window_state == "REST_OFFTASK":
                summary.rest_offtask_windows += 1

            watch = window.get("watch")
            if not isinstance(watch, dict):
                _add(findings, "ERROR", session, f"{location}.watch", f"Expected object, got {type(watch).__name__}.")
            else:
                for field in WATCH_FIELDS:
                    if field not in watch:
                        _add(findings, "ERROR", session, f"{location}.watch.{field}", "Missing field.")
                fs_hz = watch.get("fs_hz")
                if not isinstance(fs_hz, int) or isinstance(fs_hz, bool) or fs_hz <= 0:
                    _add(findings, "ERROR", session, f"{location}.watch.fs_hz", "Expected positive integer.")
                hr_count = _check_numeric_list(findings, session, f"{location}.watch.hr_bpm", watch.get("hr_bpm"), required_non_empty=trainable)
                ppg_count = _check_numeric_list(findings, session, f"{location}.watch.ppg_raw", watch.get("ppg_raw"), required_non_empty=trainable)
                if trainable and isinstance(fs_hz, int) and hr_count > 0 and ppg_count > 0:
                    expected_ppg_count = hr_count * fs_hz
                    if abs(ppg_count - expected_ppg_count) > fs_hz:
                        _add(findings, "WARN", session, f"{location}.watch", "ppg_raw length is not close to len(hr_bpm) * fs_hz.")

            keyboard_event_len = _check_keyboard_events(
                findings,
                session,
                f"{location}.keyboard",
                window.get("keyboard"),
                required_complete=trainable,
            )
            if trainable and keyboard_event_len == 0 and window_state == "WORK_ACTIVE":
                _add(findings, "WARN", session, f"{location}.keyboard.events", "WORK_ACTIVE window has no keyboard events.")

            label_score = label_events_by_id.get(expected_window_id)
            label_ok = _check_label_score(
                findings,
                session,
                f"label_events[{expected_window_id}].label_score",
                label_score,
                required=trainable,
            )
            if trainable and label_ok:
                summary.trainable_windows += 1
            if trainable and label_ok:
                summary.completed_windows += 1

    summary.warnings = sum(1 for item in findings if item.severity == "WARN")
    summary.errors = sum(1 for item in findings if item.severity == "ERROR")
    return summary, findings


def check_capture_file(capture_file: Path, participant_id: str, session_id: str, task_id: str | None = None) -> tuple[SessionSummary, list[Finding]]:
    session = _session_key(participant_id, session_id)
    if not capture_file.exists():
        summary = SessionSummary(
            participant_id=participant_id,
            session_id=session_id,
            task_id=task_id,
            capture_file=str(capture_file),
            exists=False,
            errors=1,
        )
        return summary, [Finding("ERROR", session, "capture.json", f"Missing capture file: {capture_file}")]
    try:
        payload = read_json(capture_file)
    except json.JSONDecodeError as exc:
        summary = SessionSummary(
            participant_id=participant_id,
            session_id=session_id,
            task_id=task_id,
            capture_file=str(capture_file),
            exists=True,
            errors=1,
        )
        return summary, [Finding("ERROR", session, "capture.json", f"Invalid JSON: {exc}")]
    return _check_capture_payload(payload, capture_file, participant_id, session_id, task_id)


def _print_text_report(summaries: list[SessionSummary], findings: list[Finding]) -> None:
    total_errors = sum(item.errors for item in summaries)
    total_warnings = sum(item.warnings for item in summaries)
    trainable_windows = sum(item.trainable_windows for item in summaries)
    print("Stage 1 capture data check")
    print(f"sessions={len(summaries)} trainable_windows={trainable_windows} errors={total_errors} warnings={total_warnings}")
    print()
    for summary in summaries:
        status = "OK" if summary.errors == 0 else "ERROR"
        print(
            f"[{status}] {summary.participant_id}/{summary.session_id} "
            f"baseline_complete={summary.baseline_complete} "
            f"trainable_windows={summary.trainable_windows} "
            f"rest_offtask_windows={summary.rest_offtask_windows} "
            f"errors={summary.errors} warnings={summary.warnings}"
        )
    if findings:
        print()
        print("Findings")
        for item in findings:
            print(f"{item.severity} {item.session} {item.location}: {item.message}")


def _print_json_report(summaries: list[SessionSummary], findings: list[Finding]) -> None:
    payload = {
        "summary": {
            "sessions": len(summaries),
            "trainable_windows": sum(item.trainable_windows for item in summaries),
            "errors": sum(item.errors for item in summaries),
            "warnings": sum(item.warnings for item in summaries),
        },
        "sessions": [asdict(item) for item in summaries],
        "findings": [asdict(item) for item in findings],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only validation for Stage 1 capture.json files.")
    parser.add_argument("--participant", help="Participant id such as P01")
    parser.add_argument("--session", help="Session id such as S01")
    parser.add_argument("--capture-file", help="Check one explicit capture.json path")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON report")
    args = parser.parse_args()

    targets: list[tuple[str, str, str | None, Path]] = []
    if args.capture_file:
        if not (args.participant and args.session):
            raise SystemExit("--capture-file requires --participant and --session.")
        targets.append((args.participant, args.session, None, Path(args.capture_file)))
    elif args.participant and args.session:
        targets.append((args.participant, args.session, None, capture_path(args.participant, args.session)))
    elif args.participant or args.session:
        raise SystemExit("--participant and --session must be provided together.")
    else:
        for row, capture_file, _ in iter_schedule_sessions():
            targets.append((row["participant_id"], row["session_id"], row.get("task_id"), capture_file))

    summaries: list[SessionSummary] = []
    findings: list[Finding] = []
    for participant_id, session_id, task_id, capture_file in targets:
        summary, session_findings = check_capture_file(capture_file, participant_id, session_id, task_id)
        summaries.append(summary)
        findings.extend(session_findings)

    if args.json:
        _print_json_report(summaries, findings)
    else:
        _print_text_report(summaries, findings)

    if any(summary.errors for summary in summaries):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
