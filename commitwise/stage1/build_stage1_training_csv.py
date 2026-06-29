from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys

try:
    import pandas as pd
except ImportError:  # pragma: no cover
    pd = None

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from common import (  # noqa: E402
    ARTIFACT_REPORTS_DIR,
    ELIGIBLE_STATES,
    STAGE1_FEATURE_ORDER,
    capture_path,
    ensure_dirs,
    feature_path,
    iter_schedule_sessions,
    read_json,
)

SAMPLES_HEADER = ["label_score", *STAGE1_FEATURE_ORDER]
INDEX_HEADER = [
    "participant_id",
    "session_id",
    "task_id",
    "split",
    "window_id",
    "window_state",
    "eligible_for_fatigue_model",
    "label_score",
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Stage 1 training csv files from feature.json sessions.")
    parser.add_argument("--samples-out", default=str(ARTIFACT_REPORTS_DIR / "stage1_window_samples.csv"))
    parser.add_argument("--index-out", default=str(ARTIFACT_REPORTS_DIR / "stage1_window_index.csv"))
    parser.add_argument("--samples-xlsx-out", default=str(ARTIFACT_REPORTS_DIR / "stage1_window_samples.xlsx"))
    parser.add_argument("--index-xlsx-out", default=str(ARTIFACT_REPORTS_DIR / "stage1_window_index.xlsx"))
    args = parser.parse_args()

    ensure_dirs()
    sample_rows: list[dict[str, object]] = []
    index_rows: list[dict[str, object]] = []

    for row, capture_file, feature_file in iter_schedule_sessions():
        if not capture_file.exists() or not feature_file.exists():
            continue

        capture_payload = read_json(capture_file)
        feature_payload = read_json(feature_file)
        capture_windows = {window["window_id"]: window for window in capture_payload.get("raw_windows", [])}

        for feature_window in feature_payload.get("feature_windows", []):
            window_id = feature_window.get("window_id")
            capture_window = capture_windows.get(window_id)
            if capture_window is None:
                continue

            window_state = feature_window.get("window_state")
            eligible = capture_window.get("device_context", {}).get("eligible_for_fatigue_model")
            label_score = feature_window.get("label_score")

            if window_state not in ELIGIBLE_STATES:
                continue
            if eligible is not True:
                continue
            if label_score is None:
                continue

            sample_row = {"label_score": label_score}
            for feature_name in STAGE1_FEATURE_ORDER:
                sample_row[feature_name] = feature_window.get("features", {}).get(feature_name)
            sample_rows.append(sample_row)

            index_rows.append(
                {
                    "participant_id": row["participant_id"],
                    "session_id": row["session_id"],
                    "task_id": row["task_id"],
                    "split": row["split"],
                    "window_id": window_id,
                    "window_state": window_state,
                    "eligible_for_fatigue_model": eligible,
                    "label_score": label_score,
                }
            )

    samples_out = Path(args.samples_out)
    index_out = Path(args.index_out)
    samples_xlsx_out = Path(args.samples_xlsx_out)
    index_xlsx_out = Path(args.index_xlsx_out)
    samples_out.parent.mkdir(parents=True, exist_ok=True)
    index_out.parent.mkdir(parents=True, exist_ok=True)
    samples_xlsx_out.parent.mkdir(parents=True, exist_ok=True)
    index_xlsx_out.parent.mkdir(parents=True, exist_ok=True)

    with samples_out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SAMPLES_HEADER)
        writer.writeheader()
        for row in sample_rows:
            writer.writerow(row)

    with index_out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=INDEX_HEADER)
        writer.writeheader()
        for row in index_rows:
            writer.writerow(row)

    if pd is None:
        raise SystemExit("pandas is required to export stage1_window_samples.xlsx and stage1_window_index.xlsx.")

    samples_df = pd.DataFrame(sample_rows, columns=SAMPLES_HEADER)
    index_df = pd.DataFrame(index_rows, columns=INDEX_HEADER)
    analysis_df = pd.DataFrame({"label_score": samples_df["label_score"]})
    analysis_df["participant_id"] = index_df["participant_id"].astype(str) if not index_df.empty else pd.Series(dtype=str)
    for feature_name in STAGE1_FEATURE_ORDER:
        analysis_df[feature_name] = samples_df[feature_name]

    analysis_df.to_excel(samples_xlsx_out, index=False)
    index_df.to_excel(index_xlsx_out, index=False)

    print(f"Wrote {len(sample_rows)} Stage 1 samples to {samples_out}")
    print(f"Wrote {len(index_rows)} Stage 1 index rows to {index_out}")
    print(f"Wrote Stage 1 analysis Excel to {samples_xlsx_out}")
    print(f"Wrote Stage 1 index Excel to {index_xlsx_out}")


if __name__ == "__main__":
    main()
