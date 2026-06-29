from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path
import sys

THIS_DIR = Path(__file__).resolve().parent
ROOT_DIR = THIS_DIR.parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from stage2.common import ARTIFACT_PLOTS_DIR, ARTIFACT_REPORTS_DIR, ensure_dirs  # noqa: E402


def _load_rows(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open('r', encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def _remove_old_stage2_plots() -> None:
    for path in ARTIFACT_PLOTS_DIR.glob('stage2_*.png'):
        try:
            path.unlink(missing_ok=True)
        except PermissionError:
            continue


def _participant_series(rows: list[dict[str, str]], value_key: str) -> dict[str, list[tuple[int, float]]]:
    grouped: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for row in rows:
        value = row.get(value_key)
        if value in (None, ''):
            continue
        grouped[row['participant_id']].append((int(row['session_index']), float(value)))
    return grouped


def _mean_by_session(rows: list[dict[str, str]], value_key: str) -> list[tuple[int, float]]:
    bucket: dict[int, list[float]] = defaultdict(list)
    for row in rows:
        value = row.get(value_key)
        if value in (None, ''):
            continue
        bucket[int(row['session_index'])].append(float(value))
    return [(index, sum(values) / len(values)) for index, values in sorted(bucket.items())]


def _save_fit_trajectory(path: Path, rows: list[dict[str, str]]) -> None:
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 3, figsize=(14.0, 8.0), sharex=True, sharey=True)
    metrics = [
        ('cumulative_fatigue_fit', 'Fatigue fit', '#2A6F97'),
        ('cumulative_code_risk_fit', 'Code-risk fit', '#C84C31'),
        ('cumulative_action_fit', 'Action fit trajectory', '#2A6F97'),
        ('cumulative_evidence_fit', 'Evidence fit trajectory', '#6B7F3A'),
        ('cumulative_reasoning_fit', 'Reasoning fit', '#6F4E7C'),
        ('cumulative_helpfulness', 'Helpfulness trajectory', '#805AD5'),
    ]
    for ax, (metric_key, title, color) in zip(axes.flatten(), metrics):
        for _, series in sorted(_participant_series(rows, metric_key).items()):
            xs = [item[0] for item in series]
            ys = [item[1] for item in series]
            ax.plot(xs, ys, color='#D0D0D0', linewidth=1.1, alpha=0.6)
        mean_series = _mean_by_session(rows, metric_key)
        ax.plot(
            [item[0] for item in mean_series],
            [item[1] for item in mean_series],
            color=color,
            linewidth=3,
            marker='o',
        )
        ax.set_title(title)
        ax.set_xlabel('Session index')
        ax.grid(True, linestyle='--', alpha=0.35)
    axes[0][0].set_ylabel('Cumulative mean score (1-7)')
    axes[1][0].set_ylabel('Cumulative mean score (1-7)')
    axes[0][0].set_ylim(1, 7)
    fig.suptitle('Stage 2 Evaluation Trend: User Fit Scores', fontsize=13)
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description='Plot Stage 2 LLM/UI/evaluation trajectories.')
    parser.parse_args()

    ensure_dirs()
    fit_trajectory_path = ARTIFACT_REPORTS_DIR / 'stage2_fit_trajectory.csv'

    if not fit_trajectory_path.exists():
        raise SystemExit(f'Missing summary csv: {fit_trajectory_path}')

    try:
        import matplotlib  # noqa: F401
    except ImportError as exc:  # pragma: no cover
        raise SystemExit('matplotlib is required for Stage 2 plotting. Please install it first.') from exc

    fit_rows = _load_rows(fit_trajectory_path)

    created_paths = [
        ARTIFACT_PLOTS_DIR / 'stage2_fit_trajectory.png',
    ]
    _remove_old_stage2_plots()
    _save_fit_trajectory(created_paths[0], fit_rows)

    for path in created_paths:
        print(f"Saved {path}")


if __name__ == '__main__':
    main()
