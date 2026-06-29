from __future__ import annotations

import math
import random
from dataclasses import dataclass


PULSE_TEMPLATE = [
    0.00,
    0.08,
    0.22,
    0.52,
    0.86,
    1.00,
    0.93,
    0.78,
    0.63,
    0.51,
    0.41,
    0.33,
    0.27,
    0.23,
    0.20,
    0.17,
    0.15,
    0.13,
    0.18,
    0.24,
    0.21,
    0.18,
    0.16,
    0.14,
    0.12,
    0.10,
    0.09,
    0.08,
    0.07,
]


@dataclass(frozen=True)
class WatchWindowTargets:
    hr_mean_bpm: float
    hr_std_bpm: float
    amplitude: float
    duration_sec: int = 300
    fs_hz: int = 60


class MockWatchAdapter:
    def __init__(self, seed: int) -> None:
        self._rng = random.Random(seed)
        self._phase_a = self._rng.uniform(0.0, math.tau)
        self._phase_b = self._rng.uniform(0.0, math.tau)
        self._phase_c = self._rng.uniform(0.0, math.tau)

    def sample_window(self, targets: WatchWindowTargets) -> dict[str, object]:
        hr_bpm = self._generate_hr_series(targets.hr_mean_bpm, targets.hr_std_bpm, targets.duration_sec)
        ppg_raw = self._generate_ppg_series(hr_bpm, targets.fs_hz, targets.amplitude)
        return {
            "fs_hz": targets.fs_hz,
            "ppg_raw": ppg_raw,
            "hr_bpm": hr_bpm,
        }

    def _generate_hr_series(self, mean_bpm: float, std_bpm: float, duration_sec: int) -> list[float]:
        hr_values: list[float] = []
        noise_scale = max(std_bpm * 0.25, 0.15)
        for second in range(duration_sec):
            wave = math.sin((second / 43.0) * math.tau + self._phase_a)
            wave += 0.55 * math.sin((second / 17.0) * math.tau + self._phase_b)
            value = mean_bpm + (std_bpm * 0.65) * wave + self._rng.uniform(-noise_scale, noise_scale)
            value = min(max(value, 48.0), 118.0)
            hr_values.append(round(value, 3))
        return hr_values

    def _generate_ppg_series(self, hr_bpm: list[float], fs_hz: int, amplitude: float) -> list[float]:
        total_samples = len(hr_bpm) * fs_hz
        baseline_level = 18.0 + self._rng.uniform(-2.5, 2.5)
        signal = [0.0] * total_samples

        for sample_index in range(total_samples):
            seconds = sample_index / fs_hz
            drift = 1.2 * math.sin((seconds / 21.0) * math.tau + self._phase_b)
            drift += 0.6 * math.sin((seconds / 7.5) * math.tau + self._phase_c)
            noise = self._rng.uniform(-0.08, 0.08)
            signal[sample_index] = baseline_level + drift + noise

        beat_time_sec = 0.2
        while beat_time_sec < len(hr_bpm):
            hr_index = min(int(beat_time_sec), len(hr_bpm) - 1)
            current_hr = max(hr_bpm[hr_index], 45.0)
            interval_sec = 60.0 / current_hr
            beat_start = int(round(beat_time_sec * fs_hz))
            local_scale = amplitude * (1.0 + 0.08 * math.sin((beat_time_sec / 13.0) * math.tau + self._phase_a))
            local_scale *= 1.0 + self._rng.uniform(-0.05, 0.05)

            for offset, template_value in enumerate(PULSE_TEMPLATE):
                sample_index = beat_start + offset
                if sample_index >= total_samples:
                    break
                signal[sample_index] += local_scale * template_value

            beat_time_sec += interval_sec

        return [round(value, 3) for value in signal]
