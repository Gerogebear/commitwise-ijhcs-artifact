from __future__ import annotations

import math
from statistics import median
from typing import Any

from common import ELIGIBLE_STATES, STAGE1_FEATURE_ORDER

VALID_KEY_CLASSES = {"normal", "backspace", "delete", "enter", "tab", "arrow", "space", "other"}
BACKSPACE_CLASSES = {"backspace", "delete"}


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _std(values: list[float]) -> float | None:
    if not values:
        return None
    mean_value = sum(values) / len(values)
    return math.sqrt(sum((value - mean_value) ** 2 for value in values) / len(values))


def _median(values: list[float]) -> float | None:
    return float(median(values)) if values else None


def _percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    index = q * (len(ordered) - 1)
    lower = math.floor(index)
    upper = math.ceil(index)
    if lower == upper:
        return ordered[lower]
    weight = index - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def _detect_ppi_ms(ppg_raw: list[float], fs_hz: int) -> list[float]:
    if fs_hz <= 0 or len(ppg_raw) < 3:
        return []

    smoothed: list[float] = []
    for index, value in enumerate(ppg_raw):
        left = ppg_raw[index - 1] if index > 0 else value
        right = ppg_raw[index + 1] if index + 1 < len(ppg_raw) else value
        smoothed.append((left + value + right) / 3.0)

    p95 = _percentile(smoothed, 0.95)
    p50 = _percentile(smoothed, 0.50)
    if p95 is None or p50 is None:
        return []

    threshold = p50 + 0.25 * (p95 - p50)
    min_distance = max(int(fs_hz * 0.4), 1)
    peaks: list[int] = []

    for index in range(1, len(smoothed) - 1):
        current = smoothed[index]
        if current < threshold:
            continue
        if current < smoothed[index - 1] or current < smoothed[index + 1]:
            continue
        if peaks and index - peaks[-1] < min_distance:
            if current > smoothed[peaks[-1]]:
                peaks[-1] = index
            continue
        peaks.append(index)

    intervals_ms = [((right - left) / fs_hz) * 1000.0 for left, right in zip(peaks, peaks[1:])]
    return [value for value in intervals_ms if 400.0 <= value <= 1500.0]


def _rmssd(values: list[float]) -> float | None:
    if len(values) < 2:
        return None
    deltas = [right - left for left, right in zip(values, values[1:])]
    if not deltas:
        return None
    return math.sqrt(sum(delta * delta for delta in deltas) / len(deltas))


def _valid_keyboard_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    valid = []
    for event in events:
        key_class = event.get("key_class")
        press_ms = event.get("press_ms")
        release_ms = event.get("release_ms")
        if key_class not in VALID_KEY_CLASSES:
            continue
        if not isinstance(press_ms, (int, float)) or not isinstance(release_ms, (int, float)):
            continue
        valid.append(event)
    valid.sort(key=lambda item: (item.get("press_ms", 0), item.get("event_index", 0)))
    return valid


def _keyboard_features(events: list[dict[str, Any]], baseline: dict[str, Any], window_state: str | None) -> dict[str, float | None]:
    valid_events = _valid_keyboard_events(events)
    if window_state == "WORK_THINKING" and not valid_events:
        return {
            "IKM": None,
            "HOM": None,
            "BSR": None,
            "BSM": None,
            "PBS": None,
            "DIK": None,
            "DBS": None,
            "DPB": None,
        }

    if not valid_events:
        return {
            "IKM": None,
            "HOM": None,
            "BSR": None,
            "BSM": None,
            "PBS": None,
            "DIK": None,
            "DBS": None,
            "DPB": None,
        }

    press_deltas: list[float] = []
    hold_times: list[float] = []
    backspace_bursts: list[int] = []
    backspace_count = 0
    pre_burst_intervals: list[float] = []

    for previous, current in zip(valid_events, valid_events[1:]):
        delta = float(current["press_ms"]) - float(previous["press_ms"])
        if 0.0 < delta <= 5000.0:
            press_deltas.append(delta)

    for event in valid_events:
        hold = float(event["release_ms"]) - float(event["press_ms"])
        if hold >= 0.0:
            hold_times.append(hold)

    index = 0
    while index < len(valid_events):
        event = valid_events[index]
        if event["key_class"] in BACKSPACE_CLASSES:
            burst_start = index
            while index < len(valid_events) and valid_events[index]["key_class"] in BACKSPACE_CLASSES:
                index += 1
            burst_length = index - burst_start
            backspace_bursts.append(burst_length)
            backspace_count += burst_length
            if burst_start > 0:
                previous_event = valid_events[burst_start - 1]
                pre_burst_intervals.append(float(valid_events[burst_start]["press_ms"]) - float(previous_event["press_ms"]))
        else:
            index += 1

    ikm = _median(press_deltas)
    hom = _median(hold_times)
    valid_key_count = len(valid_events)
    bsr = (backspace_count / valid_key_count) if valid_key_count else None
    bsm = float(median(backspace_bursts)) if backspace_bursts else 0.0

    if pre_burst_intervals:
        if ikm is not None:
            slowing_values = [interval - ikm for interval in pre_burst_intervals]
            pbs = _median(slowing_values)
        else:
            pbs = _median(pre_burst_intervals)
    else:
        pbs = 0.0 if valid_key_count else None

    baseline_ikb = baseline.get("IKB")
    baseline_bsb = baseline.get("BSB")
    baseline_pbb = baseline.get("PBB")

    dik = (ikm - baseline_ikb) if ikm is not None and isinstance(baseline_ikb, (int, float)) else None
    dbs = (bsr - baseline_bsb) if bsr is not None and isinstance(baseline_bsb, (int, float)) else None
    dpb = (pbs - baseline_pbb) if pbs is not None and isinstance(baseline_pbb, (int, float)) else None

    return {
        "IKM": ikm,
        "HOM": hom,
        "BSR": bsr,
        "BSM": bsm,
        "PBS": pbs,
        "DIK": dik,
        "DBS": dbs,
        "DPB": dpb,
    }


def _watch_features(window: dict[str, Any], baseline: dict[str, Any]) -> dict[str, float | None]:
    watch = window.get("watch", {})
    ppg_raw = [float(value) for value in watch.get("ppg_raw", []) if isinstance(value, (int, float))]
    hr_bpm = [float(value) for value in watch.get("hr_bpm", []) if isinstance(value, (int, float))]
    fs_hz = int(watch.get("fs_hz") or 60)

    pulse_intervals = _detect_ppi_ms(ppg_raw, fs_hz)
    pim = _mean(pulse_intervals)
    pis = _std(pulse_intervals)
    prm = _rmssd(pulse_intervals)
    hrm = _mean(hr_bpm)
    hrs = _std(hr_bpm)

    baseline_hrb = baseline.get("HRB")
    baseline_prb = baseline.get("PRB")
    dhr = (hrm - baseline_hrb) if hrm is not None and isinstance(baseline_hrb, (int, float)) else None
    dpr = (prm - baseline_prb) if prm is not None and isinstance(baseline_prb, (int, float)) else None

    return {
        "PIM": pim,
        "PIS": pis,
        "PRM": prm,
        "HRM": hrm,
        "HRS": hrs,
        "DHR": dhr,
        "DPR": dpr,
    }


def extract_watch_window_features(window: dict[str, Any], baseline: dict[str, Any] | None = None) -> dict[str, float | None]:
    return _watch_features(window, baseline or {})


def extract_keyboard_window_features(
    events: list[dict[str, Any]], baseline: dict[str, Any] | None = None, window_state: str | None = None
) -> dict[str, float | None]:
    return _keyboard_features(events, baseline or {}, window_state)


def extract_baseline_summary_from_raw(
    ppg_raw: list[float], hr_bpm: list[float], fs_hz: int, events: list[dict[str, Any]]
) -> dict[str, float | None]:
    watch_window = {
        "watch": {
            "fs_hz": fs_hz,
            "ppg_raw": ppg_raw,
            "hr_bpm": hr_bpm,
        }
    }
    watch_features = extract_watch_window_features(watch_window, {})
    keyboard_features = extract_keyboard_window_features(events, {}, "WORK_ACTIVE")
    return {
        "HRB": watch_features["HRM"],
        "PRB": watch_features["PRM"],
        "IKB": keyboard_features["IKM"],
        "BSB": keyboard_features["BSR"],
        "PBB": keyboard_features["PBS"],
    }


def _label_map(capture_payload: dict[str, Any]) -> dict[int, Any]:
    label_events = capture_payload.get("label_events", [])
    if label_events:
        return {
            int(item["window_id"]): item.get("label_score")
            for item in label_events
            if isinstance(item, dict) and item.get("window_id") is not None
        }
    return {
        int(window["window_id"]): window.get("label_score")
        for window in capture_payload.get("raw_windows", [])
        if isinstance(window, dict) and window.get("window_id") is not None
    }


def extract_feature_payload(capture_payload: dict[str, Any]) -> dict[str, Any]:
    baseline = capture_payload.get("baseline", {})
    label_map = _label_map(capture_payload)
    feature_windows = []

    for window in capture_payload.get("raw_windows", []):
        window_state = window.get("device_context", {}).get("window_state")
        watch_features = _watch_features(window, baseline)
        keyboard_features = _keyboard_features(window.get("keyboard", {}).get("events", []), baseline, window_state)

        feature_values = {feature_name: None for feature_name in STAGE1_FEATURE_ORDER}
        feature_values.update(watch_features)
        feature_values.update(keyboard_features)

        if window_state == "REST_OFFTASK":
            feature_values = {feature_name: None for feature_name in STAGE1_FEATURE_ORDER}

        feature_windows.append(
            {
                "window_id": window.get("window_id"),
                "window_state": window_state,
                "label_score": label_map.get(window.get("window_id")),
                "features": feature_values,
            }
        )

    return {
        "participant_id": capture_payload.get("participant_id"),
        "session_id": capture_payload.get("session_id"),
        "task_id": capture_payload.get("task_id"),
        "feature_windows": feature_windows,
    }
