# configs

This directory stores the experiment schedule files.

## Files

- `stage1_schedule.csv`
  - Formal Stage 1 task schedule.
  - Covers `P01-P14` and `S01-S08`.
- `stage2_schedule.csv`
  - Formal Stage 2 task schedule.
  - Covers `P01-P10` and `S01-S10`.

## Columns

- `participant_id`
  - Participant identifier in the `Pxx` format.
- `session_id`
  - Formal session identifier in the `Sxx` format.
- `task_id`
  - Linked task repository identifier in the `Txx` format.
- `split`
  - Participant-level split. Windows are not randomly split across train/test sets.

## Rules

- Stage 1 rotates across `T01-T08`.
- Stage 2 rotates across `T01-T10`.
- Sessions from the same participant are assigned to different tasks.
- Train/test splits are participant-based.
