from __future__ import annotations

import random
import threading
import time
from dataclasses import dataclass
from typing import Any

try:
    from pynput import keyboard as pynput_keyboard
except Exception:  # pragma: no cover
    pynput_keyboard = None


NON_BACKSPACE_CLASSES = ("normal", "normal", "normal", "normal", "enter", "tab", "space", "arrow", "other")


@dataclass(frozen=True)
class KeyboardWindowTargets:
    window_state: str
    event_count: int
    ikm_ms: float
    hold_ms: float
    backspace_ratio: float
    backspace_burst_median: float
    pre_backspace_slowing_ms: float
    duration_ms: int = 300_000


class MockKeyboardListener:
    def __init__(self, seed: int) -> None:
        self._rng = random.Random(seed)

    def sample_window_events(self, targets: KeyboardWindowTargets) -> list[dict[str, Any]]:
        if targets.window_state == "REST_OFFTASK":
            return []

        if targets.window_state == "WORK_THINKING":
            event_count = max(0, min(targets.event_count, 24))
        else:
            event_count = max(0, targets.event_count)

        if event_count == 0:
            return []

        total_backspace = min(event_count - 1, max(0, int(round(event_count * targets.backspace_ratio))))
        burst_target = max(1, int(round(targets.backspace_burst_median)))
        events: list[dict[str, Any]] = []
        initial_max = max(120.0, min(1100.0, targets.duration_ms * 0.08))
        current_press = self._rng.uniform(40.0, initial_max)
        time_limit = max(180.0, targets.duration_ms - 120.0)

        while len(events) < event_count and current_press < time_limit:
            remaining = event_count - len(events)
            remaining_backspace = max(0, total_backspace - self._count_backspaces(events))
            reserve_for_backspace = remaining_backspace if remaining_backspace > 0 else 0
            max_normal = max(1, remaining - reserve_for_backspace)

            normal_burst = min(max_normal, self._rng.randint(5, 16) if targets.window_state == "WORK_ACTIVE" else self._rng.randint(1, 5))
            for _ in range(normal_burst):
                if len(events) >= event_count:
                    break
                current_press += self._sample_gap(targets.ikm_ms, targets.window_state)
                events.append(self._build_event(events, current_press, targets.hold_ms, self._sample_non_backspace()))
                if len(events) >= event_count:
                    break

            remaining_backspace = max(0, total_backspace - self._count_backspaces(events))
            if remaining_backspace <= 0 or len(events) >= event_count:
                continue

            current_press += max(0.0, targets.ikm_ms + targets.pre_backspace_slowing_ms + self._rng.uniform(-25.0, 25.0))
            burst_len = min(remaining_backspace, max(1, int(round(self._rng.gauss(burst_target, 0.55)))))
            for _ in range(burst_len):
                if len(events) >= event_count:
                    break
                events.append(self._build_event(events, current_press, targets.hold_ms, "backspace"))
                current_press += max(70.0, targets.ikm_ms * 0.55 + self._rng.uniform(-18.0, 18.0))

        events = events[:event_count]
        for index, event in enumerate(events, start=1):
            event["event_index"] = index
        return events

    def _count_backspaces(self, events: list[dict[str, Any]]) -> int:
        return sum(1 for event in events if event["key_class"] == "backspace")

    def _sample_gap(self, ikm_ms: float, window_state: str) -> float:
        if window_state == "WORK_THINKING":
            return max(350.0, ikm_ms * 2.4 + self._rng.uniform(-90.0, 140.0))
        return max(80.0, ikm_ms + self._rng.uniform(-45.0, 65.0))

    def _sample_non_backspace(self) -> str:
        return self._rng.choice(NON_BACKSPACE_CLASSES)

    def _build_event(self, events: list[dict[str, Any]], press_ms: float, hold_ms: float, key_class: str) -> dict[str, Any]:
        local_hold = max(25.0, hold_ms + self._rng.uniform(-18.0, 22.0))
        return {
            "event_index": len(events) + 1,
            "key_class": key_class,
            "press_ms": int(round(press_ms)),
            "release_ms": int(round(press_ms + local_hold)),
        }


def pynput_available() -> bool:
    return pynput_keyboard is not None


def _key_identity(key: Any) -> str:
    if pynput_keyboard is None:
        return str(key)
    if isinstance(key, pynput_keyboard.KeyCode):
        return f"code:{key.vk}:{key.char}"
    return f"key:{getattr(key, 'name', str(key))}"


def _classify_key(key: Any) -> str | None:
    if pynput_keyboard is None:
        return None

    if isinstance(key, pynput_keyboard.KeyCode):
        if key.char is None:
            return "other"
        if key.char == " ":
            return "space"
        return "normal"

    if key in (pynput_keyboard.Key.backspace,):
        return "backspace"
    if key in (pynput_keyboard.Key.delete,):
        return "delete"
    if key in (pynput_keyboard.Key.enter, pynput_keyboard.Key.return_key):
        return "enter"
    if key == pynput_keyboard.Key.tab:
        return "tab"
    if key in (pynput_keyboard.Key.left, pynput_keyboard.Key.right, pynput_keyboard.Key.up, pynput_keyboard.Key.down):
        return "arrow"
    if key == pynput_keyboard.Key.space:
        return "space"
    return "other"


class LiveKeyboardRecorder:
    def __init__(self) -> None:
        if pynput_keyboard is None:
            raise RuntimeError("pynput is not available for live keyboard recording.")
        self._lock = threading.Lock()
        self._listener: Any | None = None
        self._active = False
        self._origin = 0.0
        self._events: list[dict[str, Any]] = []
        self._pressed: dict[str, dict[str, Any]] = {}

    def start(self) -> None:
        if self._listener is not None:
            return
        self._listener = pynput_keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
        self._listener.start()

    def stop(self) -> None:
        listener = self._listener
        self._listener = None
        if listener is not None:
            listener.stop()

    def begin_segment(self) -> None:
        self.start()
        with self._lock:
            self._events = []
            self._pressed = {}
            self._origin = time.perf_counter()
            self._active = True

    def end_segment(self) -> list[dict[str, Any]]:
        with self._lock:
            end_ms = int(round((time.perf_counter() - self._origin) * 1000.0))
            self._active = False
            for event in self._pressed.values():
                event["release_ms"] = max(int(event["press_ms"]), end_ms)
            self._pressed = {}
            finalized = [
                {
                    "event_index": index,
                    "key_class": event["key_class"],
                    "press_ms": int(event["press_ms"]),
                    "release_ms": int(event["release_ms"]),
                }
                for index, event in enumerate(self._events, start=1)
            ]
            self._events = []
            return finalized

    def _on_press(self, key: Any) -> None:
        with self._lock:
            if not self._active:
                return
            key_class = _classify_key(key)
            if key_class is None:
                return
            identity = _key_identity(key)
            if identity in self._pressed:
                return
            press_ms = int(round((time.perf_counter() - self._origin) * 1000.0))
            event = {
                "key_class": key_class,
                "press_ms": press_ms,
                "release_ms": press_ms,
            }
            self._events.append(event)
            self._pressed[identity] = event

    def _on_release(self, key: Any) -> None:
        with self._lock:
            if not self._active:
                return
            identity = _key_identity(key)
            event = self._pressed.pop(identity, None)
            if event is None:
                return
            release_ms = int(round((time.perf_counter() - self._origin) * 1000.0))
            event["release_ms"] = max(int(event["press_ms"]), release_ms)
