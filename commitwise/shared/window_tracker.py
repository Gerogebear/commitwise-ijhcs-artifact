from __future__ import annotations

import ctypes
import os
import threading
import time
from collections import Counter
from dataclasses import dataclass
from ctypes import wintypes


PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
ON_TASK_APPS = {
    "code.exe",
    "code - insiders.exe",
    "devenv.exe",
    "wt.exe",
    "windowsterminal.exe",
    "cmd.exe",
    "powershell.exe",
    "pwsh.exe",
    "bash.exe",
    "python.exe",
    "cmake.exe",
    "ninja.exe",
}


@dataclass(frozen=True)
class WindowSnapshot:
    app_name: str | None
    title: str | None
    captured_at: float


@dataclass(frozen=True)
class WindowActivitySummary:
    foreground_app: str | None
    foreground_title: str | None
    sample_count: int
    on_task_ratio: float


def _user32() -> ctypes.WinDLL | None:
    return getattr(ctypes, "windll", None).user32 if hasattr(ctypes, "windll") else None


def _kernel32() -> ctypes.WinDLL | None:
    return getattr(ctypes, "windll", None).kernel32 if hasattr(ctypes, "windll") else None


def foreground_window_snapshot() -> WindowSnapshot:
    user32 = _user32()
    kernel32 = _kernel32()
    if user32 is None or kernel32 is None:
        return WindowSnapshot(app_name=None, title=None, captured_at=time.time())

    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return WindowSnapshot(app_name=None, title=None, captured_at=time.time())

    title_buffer = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, title_buffer, len(title_buffer))
    title = title_buffer.value or None

    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    app_name = None

    if pid.value:
        process_handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if process_handle:
            try:
                path_length = wintypes.DWORD(1024)
                path_buffer = ctypes.create_unicode_buffer(path_length.value)
                if kernel32.QueryFullProcessImageNameW(process_handle, 0, path_buffer, ctypes.byref(path_length)):
                    app_name = os.path.basename(path_buffer.value) or None
            finally:
                kernel32.CloseHandle(process_handle)

    return WindowSnapshot(app_name=app_name, title=title, captured_at=time.time())


class LiveWindowTracker:
    def __init__(self, sample_interval_sec: float = 1.0) -> None:
        self._sample_interval_sec = max(0.25, sample_interval_sec)
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._active = False
        self._samples: list[WindowSnapshot] = []

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="stage1-window-tracker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        thread = self._thread
        self._thread = None
        if thread is not None:
            thread.join(timeout=1.5)

    def begin_segment(self) -> None:
        self.start()
        with self._lock:
            self._samples = [foreground_window_snapshot()]
            self._active = True

    def end_segment(self) -> WindowActivitySummary:
        with self._lock:
            self._active = False
            samples = list(self._samples)
            self._samples = []

        if not samples:
            return WindowActivitySummary(
                foreground_app=None,
                foreground_title=None,
                sample_count=0,
                on_task_ratio=0.0,
            )

        app_counter = Counter(snapshot.app_name for snapshot in samples if snapshot.app_name)
        title_counter = Counter(snapshot.title for snapshot in samples if snapshot.title)
        foreground_app = app_counter.most_common(1)[0][0] if app_counter else None
        foreground_title = title_counter.most_common(1)[0][0] if title_counter else None
        on_task_hits = sum(1 for snapshot in samples if is_on_task_app(snapshot.app_name, snapshot.title))
        return WindowActivitySummary(
            foreground_app=foreground_app,
            foreground_title=foreground_title,
            sample_count=len(samples),
            on_task_ratio=on_task_hits / len(samples),
        )

    def _run(self) -> None:
        while not self._stop_event.wait(self._sample_interval_sec):
            with self._lock:
                if not self._active:
                    continue
                self._samples.append(foreground_window_snapshot())


def is_on_task_app(app_name: str | None, title: str | None = None) -> bool:
    lowered_app = (app_name or "").strip().lower()
    lowered_title = (title or "").strip().lower()
    if lowered_app in ON_TASK_APPS:
        return True
    if lowered_app.startswith("code"):
        return True
    return "visual studio code" in lowered_title


def classify_stage1_window_state(summary: WindowActivitySummary, event_count: int) -> str:
    on_task = is_on_task_app(summary.foreground_app, summary.foreground_title) or summary.on_task_ratio >= 0.45
    if on_task:
        if event_count >= 6:
            return "WORK_ACTIVE"
        return "WORK_THINKING"

    if event_count >= 18:
        return "WORK_ACTIVE"
    if event_count >= 1:
        return "WORK_THINKING"
    return "REST_OFFTASK"
