from __future__ import annotations

import argparse
import csv
import json
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score, mean_absolute_error, mean_squared_error, r2_score


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_RUN_DIR = ROOT_DIR / "artifacts" / "stage1_xai" / "current"
DEFAULT_PREDICTIONS = DEFAULT_RUN_DIR / "reports" / "stage1_xgboost_predictions.csv"

METRIC_ORDER = ("r2", "rmse", "mae", "accuracy", "balanced_accuracy", "macro_f1")
THRESHOLD_GRID_LOW = (2.5, 2.75, 3.0, 3.25, 3.5)
THRESHOLD_GRID_HIGH = (5.5, 5.75, 6.0, 6.25, 6.5)


def _read_rows(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    parsed: list[dict[str, Any]] = []
    for row in rows:
        parsed.append(
            {
                "split": row["split"],
                "participant_id": row["participant_id"],
                "y_true": float(row["y_true"]),
                "y_pred": float(row["y_pred"]),
            }
        )
    return parsed


def _map_tri_state(score: float, awake_cutoff: float, mild_cutoff: float) -> str:
    if score <= awake_cutoff:
        return "awake"
    if score <= mild_cutoff:
        return "mild"
    return "heavy"


def _compute_metrics(rows: list[dict[str, Any]], awake_cutoff: float = 3.0, mild_cutoff: float = 6.0) -> dict[str, float]:
    y_true = [row["y_true"] for row in rows]
    y_pred = [row["y_pred"] for row in rows]
    y_true_tri = [_map_tri_state(value, awake_cutoff, mild_cutoff) for value in y_true]
    y_pred_tri = [_map_tri_state(value, awake_cutoff, mild_cutoff) for value in y_pred]
    return {
        "r2": float(r2_score(y_true, y_pred)),
        "rmse": float(math.sqrt(mean_squared_error(y_true, y_pred))),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "accuracy": float(accuracy_score(y_true_tri, y_pred_tri)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true_tri, y_pred_tri)),
        "macro_f1": float(f1_score(y_true_tri, y_pred_tri, average="macro")),
    }


def _quantile_edges(values: list[float], bins: int) -> list[float]:
    ordered = sorted(values)
    edges = [-math.inf]
    for q in range(1, bins):
        index = (len(ordered) - 1) * q / bins
        lower = math.floor(index)
        upper = math.ceil(index)
        if lower == upper:
            value = ordered[lower]
        else:
            weight = index - lower
            value = ordered[lower] * (1.0 - weight) + ordered[upper] * weight
        edges.append(value)
    edges.append(math.inf)
    return edges


def _bin_rows(rows: list[dict[str, Any]], edges: list[float]) -> list[list[dict[str, Any]]]:
    bins: list[list[dict[str, Any]]] = [[] for _ in range(len(edges) - 1)]
    for row in rows:
        value = row["y_pred"]
        for idx in range(len(edges) - 1):
            left = edges[idx]
            right = edges[idx + 1]
            if idx == 0:
                in_bin = value <= right
            else:
                in_bin = left < value <= right
            if in_bin:
                bins[idx].append(row)
                break
    return bins


def _percentile(sorted_values: list[float], q: float) -> float:
    index = q * (len(sorted_values) - 1)
    lower = math.floor(index)
    upper = math.ceil(index)
    if lower == upper:
        return sorted_values[lower]
    weight = index - lower
    return sorted_values[lower] * (1.0 - weight) + sorted_values[upper] * weight


def _ci(values: list[float]) -> tuple[float, float]:
    ordered = sorted(values)
    return _percentile(ordered, 0.025), _percentile(ordered, 0.975)


def _participant_stratified_bootstrap(
    rows: list[dict[str, Any]],
    edges: list[float],
    rounds: int,
    seed: int,
) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[str(row["participant_id"])].append(row)
    participants = sorted(grouped)
    rng = random.Random(seed)

    metric_samples = {key: [] for key in METRIC_ORDER}
    slopes: list[float] = []
    intercepts: list[float] = []
    pred_means: list[list[float]] = [[] for _ in range(len(edges) - 1)]
    obs_means: list[list[float]] = [[] for _ in range(len(edges) - 1)]

    for _ in range(rounds):
        sample: list[dict[str, Any]] = []
        for participant_id in participants:
            group = grouped[participant_id]
            count = len(group)
            sample.extend(group[rng.randrange(count)] for _ in range(count))

        metrics = _compute_metrics(sample)
        for key in METRIC_ORDER:
            metric_samples[key].append(metrics[key])

        x = np.array([row["y_pred"] for row in sample], dtype=float).reshape(-1, 1)
        y = np.array([row["y_true"] for row in sample], dtype=float)
        reg = LinearRegression().fit(x, y)
        slopes.append(float(reg.coef_[0]))
        intercepts.append(float(reg.intercept_))

        for idx, bucket in enumerate(_bin_rows(sample, edges)):
            if not bucket:
                continue
            pred_means[idx].append(float(statistics.mean(row["y_pred"] for row in bucket)))
            obs_means[idx].append(float(statistics.mean(row["y_true"] for row in bucket)))

    return {
        "metric_ci": {
            key: {
                "lo": _ci(values)[0],
                "hi": _ci(values)[1],
            }
            for key, values in metric_samples.items()
        },
        "calibration_slope_ci": {"lo": _ci(slopes)[0], "hi": _ci(slopes)[1]},
        "calibration_intercept_ci": {"lo": _ci(intercepts)[0], "hi": _ci(intercepts)[1]},
        "bin_pred_ci": [
            {"lo": _ci(values)[0], "hi": _ci(values)[1]} if values else {"lo": math.nan, "hi": math.nan}
            for values in pred_means
        ],
        "bin_obs_ci": [
            {"lo": _ci(values)[0], "hi": _ci(values)[1]} if values else {"lo": math.nan, "hi": math.nan}
            for values in obs_means
        ],
    }


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _plot_calibration(
    rows: list[dict[str, Any]],
    bin_rows: list[list[dict[str, Any]]],
    bootstrap: dict[str, Any],
    output_path: Path,
) -> None:
    x = np.array([row["y_pred"] for row in rows], dtype=float).reshape(-1, 1)
    y = np.array([row["y_true"] for row in rows], dtype=float)
    reg = LinearRegression().fit(x, y)

    pred_mean = np.array([statistics.mean(row["y_pred"] for row in bucket) for bucket in bin_rows], dtype=float)
    obs_mean = np.array([statistics.mean(row["y_true"] for row in bucket) for bucket in bin_rows], dtype=float)
    obs_lo = np.array([item["lo"] for item in bootstrap["bin_obs_ci"]], dtype=float)
    obs_hi = np.array([item["hi"] for item in bootstrap["bin_obs_ci"]], dtype=float)
    obs_err = np.vstack([obs_mean - obs_lo, obs_hi - obs_mean])

    fig, ax = plt.subplots(figsize=(6.8, 5.0), dpi=180)
    ax.plot([1.0, 9.0], [1.0, 9.0], linestyle="--", color="#9CA3AF", linewidth=1.5, label="Ideal calibration")
    ax.errorbar(
        pred_mean,
        obs_mean,
        yerr=obs_err,
        fmt="o-",
        color="#2563EB",
        ecolor="#93C5FD",
        elinewidth=1.4,
        capsize=3,
        markersize=5,
        linewidth=1.8,
        label="8-bin reliability curve",
    )
    x_line = np.linspace(1.0, 9.0, 100)
    y_line = reg.intercept_ + reg.coef_[0] * x_line
    ax.plot(x_line, y_line, color="#F59E0B", linewidth=1.6, label="Held-out linear fit")
    ax.set_xlim(1.0, 9.0)
    ax.set_ylim(1.0, 9.0)
    ax.set_xlabel("Mean predicted fatigue score")
    ax.set_ylabel("Mean observed fatigue score")
    ax.set_title("Stage 1 held-out calibration")
    ax.grid(True, linestyle=":", linewidth=0.7, alpha=0.7)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)


def _plot_threshold_heatmap(grid_rows: list[dict[str, Any]], output_path: Path) -> None:
    grid = np.full((len(THRESHOLD_GRID_HIGH), len(THRESHOLD_GRID_LOW)), np.nan, dtype=float)
    for row in grid_rows:
        col = THRESHOLD_GRID_LOW.index(float(row["awake_cutoff"]))
        row_idx = THRESHOLD_GRID_HIGH.index(float(row["mild_cutoff"]))
        grid[row_idx, col] = float(row["macro_f1"])

    fig, ax = plt.subplots(figsize=(6.4, 4.8), dpi=180)
    im = ax.imshow(grid, cmap="YlGnBu", origin="lower", aspect="auto")
    ax.set_xticks(range(len(THRESHOLD_GRID_LOW)))
    ax.set_xticklabels([str(value) for value in THRESHOLD_GRID_LOW])
    ax.set_yticks(range(len(THRESHOLD_GRID_HIGH)))
    ax.set_yticklabels([str(value) for value in THRESHOLD_GRID_HIGH])
    ax.set_xlabel("Awake/mild cutoff")
    ax.set_ylabel("Mild/heavy cutoff")
    ax.set_title("Stage 1 threshold sensitivity (macro-F1)")
    for y_idx in range(grid.shape[0]):
        for x_idx in range(grid.shape[1]):
            value = grid[y_idx, x_idx]
            ax.text(x_idx, y_idx, f"{value:.3f}", ha="center", va="center", fontsize=7, color="#111827")
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Held-out macro-F1")
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize Stage 1 calibration, confidence intervals, and threshold sensitivity.")
    parser.add_argument("--predictions", type=Path, default=DEFAULT_PREDICTIONS)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--bootstrap-rounds", type=int, default=3000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rows = _read_rows(args.predictions)
    test_rows = [row for row in rows if row["split"] == "test"]
    if not test_rows:
        raise SystemExit(f"No test rows found in {args.predictions}")

    reports_dir = args.run_dir / "reports"
    figures_dir = args.run_dir / "figures"

    base_metrics = _compute_metrics(test_rows)
    edges = _quantile_edges([row["y_pred"] for row in test_rows], bins=8)
    bins = _bin_rows(test_rows, edges)
    bootstrap = _participant_stratified_bootstrap(test_rows, edges, args.bootstrap_rounds, args.seed)

    x = np.array([row["y_pred"] for row in test_rows], dtype=float).reshape(-1, 1)
    y = np.array([row["y_true"] for row in test_rows], dtype=float)
    reg = LinearRegression().fit(x, y)

    calibration_rows: list[dict[str, Any]] = []
    for idx, bucket in enumerate(bins, start=1):
        calibration_rows.append(
            {
                "bin_id": idx,
                "rows": len(bucket),
                "mean_predicted": round(float(statistics.mean(row["y_pred"] for row in bucket)), 6),
                "mean_observed": round(float(statistics.mean(row["y_true"] for row in bucket)), 6),
                "predicted_ci_lo": round(float(bootstrap["bin_pred_ci"][idx - 1]["lo"]), 6),
                "predicted_ci_hi": round(float(bootstrap["bin_pred_ci"][idx - 1]["hi"]), 6),
                "observed_ci_lo": round(float(bootstrap["bin_obs_ci"][idx - 1]["lo"]), 6),
                "observed_ci_hi": round(float(bootstrap["bin_obs_ci"][idx - 1]["hi"]), 6),
            }
        )

    threshold_rows: list[dict[str, Any]] = []
    best_row: dict[str, Any] | None = None
    for awake_cutoff in THRESHOLD_GRID_LOW:
        for mild_cutoff in THRESHOLD_GRID_HIGH:
            if mild_cutoff <= awake_cutoff:
                continue
            metrics = _compute_metrics(test_rows, awake_cutoff=awake_cutoff, mild_cutoff=mild_cutoff)
            row = {
                "awake_cutoff": awake_cutoff,
                "mild_cutoff": mild_cutoff,
                "accuracy": round(metrics["accuracy"], 6),
                "balanced_accuracy": round(metrics["balanced_accuracy"], 6),
                "macro_f1": round(metrics["macro_f1"], 6),
            }
            threshold_rows.append(row)
            if best_row is None or row["macro_f1"] > best_row["macro_f1"]:
                best_row = row

    summary_payload = {
        "test_rows": len(test_rows),
        "bootstrap_rounds": args.bootstrap_rounds,
        "bootstrap_seed": args.seed,
        "base_metrics": {key: round(value, 6) for key, value in base_metrics.items()},
        "metric_ci": {
            key: {
                "lo": round(float(bootstrap["metric_ci"][key]["lo"]), 6),
                "hi": round(float(bootstrap["metric_ci"][key]["hi"]), 6),
            }
            for key in METRIC_ORDER
        },
        "held_out_calibration_fit": {
            "slope": round(float(reg.coef_[0]), 6),
            "intercept": round(float(reg.intercept_), 6),
            "slope_ci": {
                "lo": round(float(bootstrap["calibration_slope_ci"]["lo"]), 6),
                "hi": round(float(bootstrap["calibration_slope_ci"]["hi"]), 6),
            },
            "intercept_ci": {
                "lo": round(float(bootstrap["calibration_intercept_ci"]["lo"]), 6),
                "hi": round(float(bootstrap["calibration_intercept_ci"]["hi"]), 6),
            },
        },
        "threshold_grid": {
            "awake_cutoff_values": list(THRESHOLD_GRID_LOW),
            "mild_cutoff_values": list(THRESHOLD_GRID_HIGH),
            "base_cutoffs": {"awake_cutoff": 3.0, "mild_cutoff": 6.0},
            "best_macro_f1_setting": best_row,
        },
    }

    _write_json(reports_dir / "stage1_calibration_bootstrap_ci.json", summary_payload)
    _write_csv(
        reports_dir / "stage1_calibration_bins.csv",
        [
            "bin_id",
            "rows",
            "mean_predicted",
            "mean_observed",
            "predicted_ci_lo",
            "predicted_ci_hi",
            "observed_ci_lo",
            "observed_ci_hi",
        ],
        calibration_rows,
    )
    _write_csv(
        reports_dir / "stage1_threshold_sensitivity.csv",
        ["awake_cutoff", "mild_cutoff", "accuracy", "balanced_accuracy", "macro_f1"],
        threshold_rows,
    )

    _plot_calibration(test_rows, bins, bootstrap, figures_dir / "Fig3_Stage1_Calibration.png")
    _plot_threshold_heatmap(threshold_rows, figures_dir / "Fig4_Stage1_Threshold_Sensitivity.png")

    print(f"Wrote {reports_dir / 'stage1_calibration_bootstrap_ci.json'}")
    print(f"Wrote {reports_dir / 'stage1_calibration_bins.csv'}")
    print(f"Wrote {reports_dir / 'stage1_threshold_sensitivity.csv'}")
    print(f"Wrote {figures_dir / 'Fig3_Stage1_Calibration.png'}")
    print(f"Wrote {figures_dir / 'Fig4_Stage1_Threshold_Sensitivity.png'}")


if __name__ == "__main__":
    main()
