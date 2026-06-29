# Stage 1 Collection Logic

This document points to the current Stage 1 real-time collection flow.

## Current Source Of Truth

Use this document as the detailed reference:
- `stage1/realtime_collection_logic.md`

## Collection Order

```text
participant/session form
-> 5-minute baseline
-> 9 formal task windows, 5 minutes each
-> fatigue score 1.0-9.0 popup after each formal window
-> incremental capture.json writes
-> optional feature.json generation
```

## UI Entrypoints

- `ui/participant_session_form.py`
- `ui/fatigue_popup.py`
- `shared/ui_dialogs.py`

## Runtime Entrypoint

```powershell
python stage1/run_stage1_collection.py --realtime --use-ui --launch-vscode --force
```

## Watch Adapter

For flow testing, the project uses the mock watch adapter.
To reproduce the real experiment, connect the real watch through the device port or vendor SDK adapter. The private hardware integration is not included in this repository.
