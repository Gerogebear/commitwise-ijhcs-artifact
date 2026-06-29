from __future__ import annotations

import argparse
from pathlib import Path
import sys

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from common import capture_path, ensure_dirs, feature_path, iter_schedule_sessions, read_json, write_json  # noqa: E402
from feature_extraction import extract_feature_payload  # noqa: E402


def process_session(capture_file: Path, feature_file: Path) -> None:
    payload = read_json(capture_file)
    feature_payload = extract_feature_payload(payload)
    write_json(feature_file, feature_payload)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract Stage 1 feature.json files from capture.json files.")
    parser.add_argument("--participant", help="Participant id such as P01")
    parser.add_argument("--session", help="Session id such as S01")
    args = parser.parse_args()

    ensure_dirs()

    if args.participant and args.session:
        capture_file = capture_path(args.participant, args.session)
        feature_file = feature_path(args.participant, args.session)
        if not capture_file.exists():
            raise SystemExit(f"Missing capture file: {capture_file}")
        process_session(capture_file, feature_file)
        print(f"Wrote {feature_file}")
        return

    processed = 0
    for _, capture_file, feature_file in iter_schedule_sessions():
        if capture_file.exists():
            process_session(capture_file, feature_file)
            processed += 1
    print(f"Extracted Stage 1 features for {processed} sessions.")


if __name__ == "__main__":
    main()
