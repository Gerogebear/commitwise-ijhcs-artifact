from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys
from typing import Any

THIS_DIR = Path(__file__).resolve().parent
ROOT_DIR = THIS_DIR.parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from stage2.common import evaluation_path, iter_schedule_sessions, read_json, write_json  # noqa: E402


RATING_FIELDS = (
    "fatigue_fit",
    "code_risk_fit",
    "action_fit",
    "evidence_fit",
    "reasoning_fit",
    "helpfulness",
)

BOOL_FIELDS = ("shown_to_user", "accepted", "manual_edit")

CSV_FIELDS = (
    "participant_id",
    "session_id",
    "task_id",
    "final_fatigue_label",
    "final_code_risk",
    "final_action",
    "shown_to_user",
    "accepted",
    "manual_edit",
    "rejected_fields",
    *RATING_FIELDS,
    "evaluator_notes",
)


def _bool_text(value: Any) -> str:
    if value is True:
        return "TRUE"
    if value is False:
        return "FALSE"
    return ""


def _default_shown_to_user(action_label: Any) -> str:
    if action_label in {"FATIGUE_AWARENESS", "CODE_QUALITY_WARNING"}:
        return "TRUE"
    if action_label == "PASSIVE_STATUS_TAG":
        return "FALSE"
    return ""


def _parse_bool(value: str, field_name: str) -> bool | None:
    cleaned = value.strip().lower()
    if not cleaned:
        return None
    if cleaned in {"true", "t", "yes", "y", "1"}:
        return True
    if cleaned in {"false", "f", "no", "n", "0"}:
        return False
    raise ValueError(f"{field_name} must be TRUE or FALSE, got {value!r}")


def _parse_rating(value: str, field_name: str) -> int | None:
    cleaned = value.strip()
    if not cleaned:
        return None
    try:
        rating = int(cleaned)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an integer from 1 to 7, got {value!r}") from exc
    if not 1 <= rating <= 7:
        raise ValueError(f"{field_name} must be from 1 to 7, got {rating}")
    return rating


def _parse_rejected_fields(value: str) -> list[str] | None:
    cleaned = value.strip()
    if not cleaned:
        return None
    return [item.strip() for item in cleaned.replace("|", ";").split(";") if item.strip()]


def _session_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for schedule_row, _ in iter_schedule_sessions():
        participant_id = schedule_row["participant_id"]
        session_id = schedule_row["session_id"]
        eval_file = evaluation_path(participant_id, session_id)
        payload = read_json(eval_file) if eval_file.exists() else {}
        action_label = payload.get("final_action")
        rows.append(
            {
                "participant_id": participant_id,
                "session_id": session_id,
                "task_id": schedule_row["task_id"],
                "final_fatigue_label": payload.get("final_fatigue_label") or "",
                "final_code_risk": payload.get("final_code_risk") or "",
                "final_action": action_label or "",
                "shown_to_user": _default_shown_to_user(action_label),
                "accepted": _bool_text(payload.get("accepted", True)) or "TRUE",
                "manual_edit": _bool_text(payload.get("manual_edit", False)) or "FALSE",
                "rejected_fields": ";".join(payload.get("rejected_fields", []) or []),
                **{field_name: "" for field_name in RATING_FIELDS},
                "evaluator_notes": "",
            }
        )
    return rows


def write_template(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = _session_rows()
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote user-evaluation template for {len(rows)} session(s): {path}")


def _load_rating_rows(path: Path) -> dict[tuple[str, str], dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    result: dict[tuple[str, str], dict[str, str]] = {}
    for row in rows:
        participant_id = (row.get("participant_id") or "").strip()
        session_id = (row.get("session_id") or "").strip()
        if not participant_id or not session_id:
            continue
        key = (participant_id, session_id)
        if key in result:
            raise ValueError(f"Duplicate row for {participant_id}/{session_id}")
        result[key] = row
    return result


def import_ratings(path: Path, allow_partial: bool) -> None:
    rating_rows = _load_rating_rows(path)
    missing: list[str] = []
    incomplete: list[str] = []
    updated = 0

    for schedule_row, _ in iter_schedule_sessions():
        participant_id = schedule_row["participant_id"]
        session_id = schedule_row["session_id"]
        key = (participant_id, session_id)
        row = rating_rows.get(key)
        if row is None:
            missing.append(f"{participant_id}/{session_id}")
            continue

        ratings: dict[str, int | None] = {}
        for field_name in RATING_FIELDS:
            ratings[field_name] = _parse_rating(row.get(field_name, ""), field_name)
        if any(value is None for value in ratings.values()):
            incomplete.append(f"{participant_id}/{session_id}")
            if not allow_partial:
                continue

        eval_file = evaluation_path(participant_id, session_id)
        payload = read_json(eval_file) if eval_file.exists() else {}
        for field_name, value in ratings.items():
            if value is not None or not allow_partial:
                payload[field_name] = value

        for field_name in BOOL_FIELDS:
            parsed = _parse_bool(row.get(field_name, ""), field_name)
            if parsed is not None:
                payload[field_name] = parsed

        rejected_fields = _parse_rejected_fields(row.get("rejected_fields", ""))
        if rejected_fields is not None:
            payload["rejected_fields"] = rejected_fields

        write_json(eval_file, payload)
        updated += 1

    if missing:
        raise SystemExit(f"Missing rating rows for {len(missing)} session(s): {', '.join(missing[:10])}")
    if incomplete and not allow_partial:
        raise SystemExit(
            f"Incomplete rating rows for {len(incomplete)} session(s): {', '.join(incomplete[:10])}. "
            "Fill all six 1-7 rating columns or rerun with --allow-partial."
        )
    print(f"Imported user evaluation for {updated} session(s).")
    if incomplete:
        print(f"Warning: {len(incomplete)} session(s) still have at least one blank rating field.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Export or import Stage 2 user-evaluation ratings.")
    parser.add_argument(
        "--ratings-csv",
        default=str(ROOT_DIR / "artifacts" / "reports" / "stage2_user_evaluation_template.csv"),
        help="CSV path for the user-evaluation template or completed ratings.",
    )
    parser.add_argument("--write-template", action="store_true", help="Write a blank 100-session rating template.")
    parser.add_argument("--allow-partial", action="store_true", help="Import rows even when some rating fields are blank.")
    args = parser.parse_args()

    csv_path = Path(args.ratings_csv)
    if not csv_path.is_absolute():
        csv_path = ROOT_DIR / csv_path

    if args.write_template:
        write_template(csv_path)
        return
    import_ratings(csv_path, allow_partial=args.allow_partial)


if __name__ == "__main__":
    main()
