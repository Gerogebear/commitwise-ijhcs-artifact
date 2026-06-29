# Stage 1 `capture.json` Contract

## Purpose

Stores the baseline, 9 formal-window raw sequences, and window-level subjective fatigue labels for one Stage 1 session.

## Top-Level Fields

| Field | Type | Description |
| --- | --- | --- |
| `stage` | `string` | Fixed value: `stage1` |
| `participant_id` | `string` | Format such as `P01` |
| `session_id` | `string` | `S01-S08` |
| `task_id` | `string` | `T01-T08` |
| `baseline` | `object` | Independent baseline metrics |
| `label_events` | `array[9]` | Label events for the 9 formal windows |
| `raw_windows` | `array[9]` | The formal 45-minute task split into 9 five-minute windows |

## `baseline`

```json
{
  "HRB": null,
  "PRB": null,
  "IKB": null,
  "BSB": null,
  "PBB": null
}
```

## `label_events[i]`

| Field | Type | Description |
| --- | --- | --- |
| `window_id` | `int` | Fixed range: `1..9` |
| `label_score` | `number/null` | Continuous fatigue score in `1.0..9.0` |

Fatigue score semantics:
- `1.0-3.0 = awake`
- `>3.0-6.0 = mild`
- `>6.0-9.0 = heavy`

## Single `raw_windows[i]`

| Field | Type | Description |
| --- | --- | --- |
| `window_id` | `int` | Fixed range: `1..9` |
| `start_min` | `string` | Example: `0:00` |
| `end_min` | `string` | Example: `0:05` |
| `device_context.foreground_app` | `string/null` | Foreground app |
| `device_context.window_state` | `string/null` | `WORK_ACTIVE / WORK_THINKING / REST_OFFTASK` |
| `device_context.eligible_for_fatigue_model` | `bool/null` | Whether this window can enter the fatigue model |
| `watch.fs_hz` | `int` | Default: `60` |
| `watch.ppg_raw` | `array[number]` | Raw PPG sequence |
| `watch.hr_bpm` | `array[number]` | Raw HR sequence |
| `keyboard.event_count` | `int` | Keyboard event count |
| `keyboard.events` | `array` | Keyboard event list |

## Keyboard Event

```json
{
  "event_index": 1,
  "key_class": "normal",
  "press_ms": 112,
  "release_ms": 196
}
```

## Window Time Mapping

- `1`: `0:00-0:05`
- `2`: `0:05-0:10`
- `3`: `0:10-0:15`
- `4`: `0:15-0:20`
- `5`: `0:20-0:25`
- `6`: `0:25-0:30`
- `7`: `0:30-0:35`
- `8`: `0:35-0:40`
- `9`: `0:40-0:45`

## Constraints

- The baseline is independent and is not written into `raw_windows`.
- `label_score` exists only in Stage 1.
- `press_ms/release_ms` are relative to the current window start.
