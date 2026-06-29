# Stage 1 Real-Time Collection Logic

This document describes the current Stage 1 real-time collection flow.

## 1. Goal

The Stage 1 runtime collects one `session` into `capture.json` and can optionally generate `feature.json`.

```text
participant/session form
-> 5-minute baseline
-> 9 formal task windows, 5 minutes each
-> fatigue score 1.0-9.0 popup after each formal window
-> incremental capture.json writes
-> optional feature.json generation
```

The fatigue score is a continuous number in `1.0..9.0`:
- `1.0-3.0 = awake`
- `>3.0-6.0 = mild`
- `>6.0-9.0 = heavy`

## 2. Recommended Entrypoints

Real interaction:

```powershell
python stage1/run_stage1_collection.py --realtime --use-ui --launch-vscode --force
```

Development smoke test:

```powershell
python stage1/run_stage1_collection.py --realtime --participant P01 --session S01 --baseline-seconds 5 --window-seconds 5 --max-windows 1 --keyboard-source mock --auto-label --default-label 5.0 --extract-after --force
```

Resume:

```powershell
python stage1/run_stage1_collection.py --realtime --participant P01 --session S01 --resume --use-ui --launch-vscode --extract-after
```

## 3. UI Order

1. Participant/session form: `ui/participant_session_form.py`
2. Baseline instruction dialog: `shared/ui_dialogs.py`
3. Formal task instruction dialog: `shared/ui_dialogs.py`
4. Fatigue label popup after each formal window: `ui/fatigue_popup.py`
5. Completion dialog: `shared/ui_dialogs.py`

## 4. Write Logic

- Write an empty `capture.json` template after session initialization.
- Fill `baseline.HRB/PRB/IKB/BSB/PBB` after baseline collection.
- Write these fields after each formal window:
  - `device_context`
  - `watch`
  - `keyboard`
  - `label_events[i].label_score`
- If `--extract-after` is enabled, write `feature.json` after the session ends.

## 5. Resume

Basic `--resume` is supported:
- Skip baseline when baseline fields are complete.
- Skip any complete formal window.
- Continue collecting incomplete parts.

## 6. Watch Adapter

The current Stage 1 watch path uses the mock adapter for flow testing and contract validation.

To reproduce the real experiment, connect the real watch through the required device port, driver, or vendor SDK. The private hardware integration is not included in this repository.

## 7. Current Boundaries

Completed:
- Start UI
- Fatigue score popup after each 5-minute formal window
- Real-time window loop
- Incremental writes
- Live/mock keyboard backends
- Foreground-window sampling and `window_state` classification
- `--resume`

Not completed:
- Real watch hardware integration
- Full 45-minute manual acceptance record
