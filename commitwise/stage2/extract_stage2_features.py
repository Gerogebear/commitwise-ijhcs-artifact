from __future__ import annotations

import argparse
from pathlib import Path
import sys

THIS_DIR = Path(__file__).resolve().parent
ROOT_DIR = THIS_DIR.parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from stage2.common import ensure_dirs, feature_path, iter_schedule_sessions, read_json, write_json  # noqa: E402
from stage2.feature_extraction import extract_feature_payload  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract Stage 2 window features from capture.json into feature.json.")
    parser.add_argument("--participant", help="Optional participant id such as P01")
    parser.add_argument("--session", help="Optional session id such as S01")
    args = parser.parse_args()

    ensure_dirs()
    processed = 0

    for row, session_root in iter_schedule_sessions():
        participant_id = row["participant_id"]
        session_id = row["session_id"]
        if args.participant and participant_id != args.participant:
            continue
        if args.session and session_id != args.session:
            continue

        capture_file = session_root / "capture.json"
        if not capture_file.exists():
            continue
        feature_file = feature_path(participant_id, session_id)
        write_json(feature_file, extract_feature_payload(read_json(capture_file)))
        processed += 1

    print(f"Extracted Stage 2 feature.json for {processed} session(s).")


if __name__ == "__main__":
    main()
