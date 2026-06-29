"""Summarize Stage 2 interpretability variability from recorded packets.

This script is read-only with respect to the dataset. It reads the deployed
Stage 2 window SHAP records and commit-level rollup evidence, then writes
compact CSV tables for paper reporting.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import pstdev
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET_ROOT = PROJECT_ROOT / "datasets" / "stage2" / "participants"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "artifacts" / "reports"


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise ValueError(f"Expected object JSON: {path}")
    return payload


def _session_dirs(dataset_root: Path) -> list[Path]:
    return sorted(dataset_root.glob("P*/sessions/S*"))


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _percentile(sorted_values: list[float], percentile: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = percentile * (len(sorted_values) - 1)
    lower_index = int(position)
    upper_index = min(lower_index + 1, len(sorted_values) - 1)
    weight = position - lower_index
    lower = sorted_values[lower_index]
    upper = sorted_values[upper_index]
    return lower + (upper - lower) * weight


def summarize_evidence(dataset_root: Path) -> tuple[list[dict[str, Any]], Counter[str], Counter[str], int]:
    participant_sessions: dict[str, list[dict[str, float]]] = defaultdict(list)
    top1_counts: Counter[str] = Counter()
    top3_counts: Counter[str] = Counter()
    session_count = 0

    for session_dir in _session_dirs(dataset_root):
        rollup_path = session_dir / "rollup.json"
        if not rollup_path.exists():
            continue
        payload = _load_json(rollup_path)
        participant_id = str(payload.get("participant_id") or session_dir.parents[1].name)
        items = payload.get("fatigue_packet", {}).get("top_feature_contrib", [])
        if not isinstance(items, list) or not items:
            continue

        shares: dict[str, float] = {}
        for item in items:
            if not isinstance(item, dict):
                continue
            feature = item.get("feature")
            if not feature:
                continue
            shares[str(feature)] = float(item.get("share_pct") or 0.0)
        if not shares:
            continue

        session_count += 1
        participant_sessions[participant_id].append(shares)
        ranked = sorted(shares.items(), key=lambda pair: (-pair[1], pair[0]))
        top1_counts[ranked[0][0]] += 1
        for feature, _ in ranked[:3]:
            top3_counts[feature] += 1

    rows: list[dict[str, Any]] = []
    for participant_id in sorted(participant_sessions):
        sessions = participant_sessions[participant_id]
        features = sorted({feature for shares in sessions for feature in shares})
        summary: list[tuple[str, float, float]] = []
        for feature in features:
            values = [shares.get(feature, 0.0) for shares in sessions]
            summary.append((feature, _mean(values), pstdev(values) if len(values) > 1 else 0.0))
        summary.sort(key=lambda item: (-item[1], item[0]))
        top = summary[:3]
        row: dict[str, Any] = {"participant_id": participant_id, "sessions": len(sessions)}
        for index in range(3):
            if index < len(top):
                feature, mean_share, sd_share = top[index]
                row[f"feature_{index + 1}"] = feature
                row[f"mean_share_pct_{index + 1}"] = round(mean_share, 2)
                row[f"sd_share_pct_{index + 1}"] = round(sd_share, 2)
            else:
                row[f"feature_{index + 1}"] = ""
                row[f"mean_share_pct_{index + 1}"] = ""
                row[f"sd_share_pct_{index + 1}"] = ""
        rows.append(row)

    return rows, top1_counts, top3_counts, session_count


def summarize_shap(dataset_root: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int, int]:
    participant_impacts: dict[str, Counter[str]] = defaultdict(Counter)
    participant_windows: Counter[str] = Counter()
    participant_sessions: Counter[str] = Counter()
    session_feature_shares: list[dict[str, float]] = []
    participant_session_shares: dict[str, list[dict[str, float]]] = defaultdict(list)
    session_count = 0

    for session_dir in _session_dirs(dataset_root):
        window_model_path = session_dir / "window_model.json"
        if not window_model_path.exists():
            continue
        payload = _load_json(window_model_path)
        participant_id = str(payload.get("participant_id") or session_dir.parents[1].name)
        windows = payload.get("window_predictions", [])
        if not isinstance(windows, list):
            continue

        saw_window = False
        for window in windows:
            if not isinstance(window, dict):
                continue
            top_shap = window.get("top_shap", [])
            if not isinstance(top_shap, list) or not top_shap:
                continue
            saw_window = True
            participant_windows[participant_id] += 1
            for item in top_shap:
                if not isinstance(item, dict):
                    continue
                feature = item.get("feature")
                if not feature:
                    continue
                participant_impacts[participant_id][str(feature)] += abs(float(item.get("impact") or 0.0))
        if saw_window:
            session_count += 1
            participant_sessions[participant_id] += 1
            session_counter: Counter[str] = Counter()
            for window in windows:
                if not isinstance(window, dict):
                    continue
                top_shap = window.get("top_shap", [])
                if not isinstance(top_shap, list):
                    continue
                for item in top_shap:
                    if not isinstance(item, dict):
                        continue
                    feature = item.get("feature")
                    if not feature:
                        continue
                    session_counter[str(feature)] += abs(float(item.get("impact") or 0.0))
            session_total = sum(session_counter.values())
            if session_total > 0:
                normalized_shares = {
                    feature: value / session_total * 100.0
                    for feature, value in session_counter.items()
                }
                session_feature_shares.append(normalized_shares)
                participant_session_shares[participant_id].append(normalized_shares)

    rows: list[dict[str, Any]] = []
    for participant_id in sorted(participant_impacts):
        impacts = participant_impacts[participant_id]
        total = sum(impacts.values())
        ranked = sorted(impacts.items(), key=lambda pair: (-pair[1], pair[0]))[:3]
        row: dict[str, Any] = {
            "participant_id": participant_id,
            "sessions": participant_sessions[participant_id],
            "windows": participant_windows[participant_id],
        }
        for index in range(3):
            if index < len(ranked) and total > 0:
                feature, impact = ranked[index]
                row[f"feature_{index + 1}"] = feature
                row[f"normalized_abs_impact_pct_{index + 1}"] = round(impact / total * 100.0, 2)
            else:
                row[f"feature_{index + 1}"] = ""
                row[f"normalized_abs_impact_pct_{index + 1}"] = ""
        rows.append(row)

    stability_rows: list[dict[str, Any]] = []
    all_features = sorted({feature for shares in session_feature_shares for feature in shares})
    feature_session_values: dict[str, list[float]] = {
        feature: [shares.get(feature, 0.0) for shares in session_feature_shares]
        for feature in all_features
    }
    participant_feature_means: dict[str, dict[str, float]] = {}
    for participant_id in sorted(participant_session_shares):
        participant_feature_means[participant_id] = {}
        shares_list = participant_session_shares[participant_id]
        for feature in all_features:
            participant_feature_means[participant_id][feature] = _mean(
                [shares.get(feature, 0.0) for shares in shares_list]
            )

    rng = random.Random(42)
    bootstrap_resamples = 5000
    session_total = len(session_feature_shares)
    for feature in all_features:
        values = feature_session_values[feature]
        boot_means: list[float] = []
        for _ in range(bootstrap_resamples):
            sample = [values[rng.randrange(session_total)] for _ in range(session_total)]
            boot_means.append(_mean(sample))
        boot_means.sort()
        participant_means = [
            participant_feature_means[participant_id][feature]
            for participant_id in sorted(participant_feature_means)
        ]
        stability_rows.append(
            {
                "feature": feature,
                "session_mean_pct": round(_mean(values), 2),
                "session_sd_pct": round(pstdev(values) if len(values) > 1 else 0.0, 2),
                "ci95_low_pct": round(_percentile(boot_means, 0.025), 2),
                "ci95_high_pct": round(_percentile(boot_means, 0.975), 2),
                "participant_mean_pct": round(_mean(participant_means), 2),
                "participant_sd_pct": round(pstdev(participant_means) if len(participant_means) > 1 else 0.0, 2),
                "sessions_nonzero": sum(1 for value in values if value > 0.0),
            }
        )
    stability_rows.sort(key=lambda row: (-float(row["session_mean_pct"]), row["feature"]))

    total_windows = sum(participant_windows.values())
    return rows, stability_rows, session_count, total_windows


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", type=Path, default=DEFAULT_DATASET_ROOT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    evidence_rows, top1_counts, top3_counts, evidence_sessions = summarize_evidence(args.dataset_root)
    shap_rows, shap_stability_rows, shap_sessions, shap_windows = summarize_shap(args.dataset_root)

    evidence_path = args.output_dir / "stage2_evidence_variability_by_participant.csv"
    shap_path = args.output_dir / "stage2_shap_variability_by_participant.csv"
    shap_stability_path = args.output_dir / "stage2_shap_stability_summary.csv"
    _write_csv(evidence_path, evidence_rows)
    _write_csv(shap_path, shap_rows)
    _write_csv(shap_stability_path, shap_stability_rows)

    print(f"Evidence sessions: {evidence_sessions}")
    print(f"SHAP sessions: {shap_sessions}")
    print(f"SHAP windows: {shap_windows}")
    print("Top-1 evidence counts:", dict(top1_counts.most_common()))
    print("Top-3 evidence counts:", dict(top3_counts.most_common()))
    print(f"Wrote {evidence_path}")
    print(f"Wrote {shap_path}")
    print(f"Wrote {shap_stability_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
