from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "source_data"
OUT_DIR = ROOT / "figures" / "generated_from_public_data"

PALETTE = {
    "blue": "#4C78A8",
    "orange": "#F58518",
    "green": "#54A24B",
    "red": "#E45756",
    "teal": "#72B7B2",
    "gray": "#6B7280",
}


def _save(fig: plt.Figure, name: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(
        OUT_DIR / f"{name}.pdf",
        bbox_inches="tight",
        metadata={
            "Creator": "CommitWise public source-data redraw script",
            "Producer": "Matplotlib",
            "CreationDate": None,
            "ModDate": None,
        },
    )
    fig.savefig(OUT_DIR / f"{name}.png", bbox_inches="tight", dpi=220)
    plt.close(fig)


def _clean_numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def draw_study1_results() -> None:
    df = pd.read_csv(DATA_DIR / "study1_results_source_data.csv")

    summary = df[df["panel"] == "a_participant_summary"].copy()
    ablation = df[df["panel"] == "c_modality_ablation"].copy()
    features = df[df["panel"] == "d_feature_evidence"].copy()

    for col in ["r2", "mae", "macro_f1"]:
        summary[col] = _clean_numeric(summary[col])
        ablation[col] = _clean_numeric(ablation[col])
    features["mae"] = _clean_numeric(features["mae"])

    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.1))

    x = np.arange(len(summary))
    width = 0.24
    axes[0].bar(x - width, summary["r2"], width=width, label="R2", color=PALETTE["blue"])
    axes[0].bar(x, summary["macro_f1"], width=width, label="Macro F1", color=PALETTE["green"])
    axes[0].bar(x + width, summary["mae"], width=width, label="MAE", color=PALETTE["orange"])
    axes[0].set_xticks(x, summary["participant_id"])
    axes[0].set_title("Held-out performance")
    axes[0].set_ylim(0, max(summary["mae"].max(), 1.2) * 1.1)
    axes[0].legend(frameon=False, fontsize=8)

    axes[1].bar(ablation["participant_id"], ablation["macro_f1"], color=PALETTE["teal"])
    axes[1].plot(ablation["participant_id"], ablation["r2"], marker="o", color=PALETTE["red"], label="R2")
    axes[1].set_title("Modality ablation")
    axes[1].set_ylabel("Score")
    axes[1].tick_params(axis="x", rotation=18)
    axes[1].legend(frameon=False, fontsize=8)

    features = features.sort_values("mae", ascending=True)
    axes[2].barh(features["participant_id"], features["mae"], color=PALETTE["gray"])
    axes[2].set_title("Feature evidence")
    axes[2].set_xlabel("Mean absolute SHAP")

    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=0.2)

    fig.suptitle("Study 1 source-data redraw", y=1.03, fontsize=13)
    _save(fig, "study1_results_from_public_source_data")


def draw_study1_appendix() -> None:
    df = pd.read_csv(DATA_DIR / "study1_appendix_audit_source_data.csv")
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.2))

    calib = df[df["panel"] == "a_calibration"].copy()
    calib["x"] = _clean_numeric(calib["x"])
    calib["y"] = _clean_numeric(calib["y"])
    axes[0, 0].plot(calib["x"], calib["y"], marker="o", color=PALETTE["blue"])
    lo = min(calib["x"].min(), calib["y"].min())
    hi = max(calib["x"].max(), calib["y"].max())
    axes[0, 0].plot([lo, hi], [lo, hi], "--", color=PALETTE["gray"], linewidth=1)
    axes[0, 0].set_title("Calibration")
    axes[0, 0].set_xlabel("Predicted score bin mean")
    axes[0, 0].set_ylabel("Observed score mean")

    thresh = df[df["panel"] == "b_threshold_sensitivity"].copy()
    thresh["x"] = _clean_numeric(thresh["x"])
    thresh["y"] = _clean_numeric(thresh["y"])
    thresh["value"] = _clean_numeric(thresh["value"])
    pivot = thresh.pivot(index="y", columns="x", values="value").sort_index(ascending=False)
    im = axes[0, 1].imshow(pivot, cmap="YlGnBu", aspect="auto")
    axes[0, 1].set_xticks(range(len(pivot.columns)), [str(v) for v in pivot.columns])
    axes[0, 1].set_yticks(range(len(pivot.index)), [str(v) for v in pivot.index])
    axes[0, 1].set_title("Threshold sensitivity")
    axes[0, 1].set_xlabel("Low threshold")
    axes[0, 1].set_ylabel("High threshold")
    fig.colorbar(im, ax=axes[0, 1], fraction=0.046, pad=0.04, label="Macro F1")

    heldout = df[df["panel"] == "c_participant_heldout"].copy()
    heldout["value"] = _clean_numeric(heldout["value"])
    heldout_pivot = heldout.pivot(index="key", columns="metric", values="value")
    heldout_pivot[["r2", "macro_f1", "mae"]].plot(kind="bar", ax=axes[1, 0], color=[PALETTE["blue"], PALETTE["green"], PALETTE["orange"]])
    axes[1, 0].set_title("Held-out participant summaries")
    axes[1, 0].set_xlabel("Public held-out label")
    axes[1, 0].legend(frameon=False, fontsize=8)

    windows = df[df["panel"] == "d_window_composition"].copy()
    windows["value"] = _clean_numeric(windows["value"])
    axes[1, 1].barh(windows["key"], windows["value"], color=PALETTE["teal"])
    axes[1, 1].set_title("Window composition")
    axes[1, 1].set_xlabel("Window count")

    for ax in axes.flat:
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=0.18)

    fig.suptitle("Study 1 appendix source-data redraw", y=1.02, fontsize=13)
    _save(fig, "study1_appendix_from_public_source_data")


def draw_study2_results() -> None:
    df = pd.read_csv(DATA_DIR / "study2_results_source_data.csv")
    fig, axes = plt.subplots(2, 3, figsize=(13.5, 7.3))

    panels = [
        ("fatigue_label", "Fatigue label distribution"),
        ("code_risk", "Code-risk distribution"),
        ("final_response", "Final response"),
        ("developer_control", "Developer control"),
    ]
    colors = [PALETTE["blue"], PALETTE["orange"], PALETTE["green"], PALETTE["teal"]]
    for ax, (panel, title), color in zip(axes.flat[:4], panels, colors):
        sub = df[df["panel"] == panel].copy()
        sub["share"] = _clean_numeric(sub["share"])
        ax.bar(sub["value"], sub["share"], color=color)
        ax.set_title(title)
        ax.set_ylim(0, max(1.0, sub["share"].max() * 1.15))
        ax.tick_params(axis="x", rotation=25)
        ax.set_ylabel("Share")

    ratings = df[df["panel"] == "ratings"].copy()
    ratings["mean"] = _clean_numeric(ratings["mean"])
    ratings["sd"] = _clean_numeric(ratings["sd"])
    x = np.arange(len(ratings))
    axes[1, 1].bar(x, ratings["mean"], yerr=ratings["sd"], capsize=3, color=PALETTE["red"], alpha=0.85)
    axes[1, 1].set_xticks(x, ratings["value"], rotation=30, ha="right")
    axes[1, 1].set_ylim(0, 7)
    axes[1, 1].set_title("User ratings")
    axes[1, 1].set_ylabel("1-7 score")

    axes[1, 2].axis("off")
    axes[1, 2].text(
        0,
        0.95,
        "Source data contain aggregate counts,\nshares, means, and standard deviations.",
        va="top",
        fontsize=10,
    )

    for ax in axes.flat[:5]:
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=0.18)

    fig.suptitle("Study 2 source-data redraw", y=1.02, fontsize=13)
    _save(fig, "study2_results_from_public_source_data")


def draw_study2_appendix() -> None:
    df = pd.read_csv(DATA_DIR / "study2_appendix_audit_source_data_sanitized.csv")
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.8))

    grid = df[df["panel"] == "a_session_path_grid"].copy()
    grid["fatigue_score"] = _clean_numeric(grid["fatigue_score"])
    pivot = grid.pivot(index="participant_id", columns="session_id", values="fatigue_score").sort_index()
    im = axes[0, 0].imshow(pivot, cmap="YlOrRd", vmin=1, vmax=9, aspect="auto")
    axes[0, 0].set_xticks(range(len(pivot.columns)), pivot.columns, rotation=45)
    axes[0, 0].set_yticks(range(len(pivot.index)), pivot.index)
    axes[0, 0].set_title("Sanitized session fatigue grid")
    fig.colorbar(im, ax=axes[0, 0], fraction=0.046, pad=0.04, label="Fatigue score")

    active = df[df["panel"] == "b_active_path_evidence"].copy()
    active["fatigue_score"] = _clean_numeric(active["fatigue_score"])
    active["public_session"] = active["participant_id"].astype(str) + "/" + active["session_id"].astype(str)
    axes[0, 1].barh(active["public_session"], active["fatigue_score"], color=PALETTE["orange"])
    axes[0, 1].set_title("Active support paths")
    axes[0, 1].set_xlabel("Fatigue score")

    context = df[df["panel"] == "c_session_context"].copy()
    context["lines_changed"] = _clean_numeric(context["lines_changed"])
    counts = context.groupby("value")["lines_changed"].agg(["count", "mean"]).sort_values("count", ascending=False)
    axes[1, 0].bar(counts.index, counts["count"], color=PALETTE["teal"])
    axes[1, 0].set_title("Session-context counts")
    axes[1, 0].set_ylabel("Session count")
    axes[1, 0].tick_params(axis="x", rotation=25)
    ax2 = axes[1, 0].twinx()
    ax2.plot(counts.index, counts["mean"], marker="o", color=PALETTE["red"], label="Mean lines changed")
    ax2.set_ylabel("Mean lines changed")
    ax2.spines["top"].set_visible(False)

    stability = df[df["panel"] == "d_feature_stability"].copy()
    for col in ["mean_pct", "ci95_low_pct", "ci95_high_pct"]:
        stability[col] = _clean_numeric(stability[col])
    stability = stability.sort_values("mean_pct", ascending=True)
    lower = stability["mean_pct"] - stability["ci95_low_pct"]
    upper = stability["ci95_high_pct"] - stability["mean_pct"]
    axes[1, 1].barh(stability["value"], stability["mean_pct"], xerr=[lower, upper], color=PALETTE["gray"], capsize=3)
    axes[1, 1].set_title("Feature stability")
    axes[1, 1].set_xlabel("Mean contribution (%)")

    for ax in axes.flat:
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="x", alpha=0.18)

    fig.suptitle("Study 2 appendix source-data redraw", y=1.02, fontsize=13)
    _save(fig, "study2_appendix_from_public_source_data")


def main() -> None:
    draw_study1_results()
    draw_study1_appendix()
    draw_study2_results()
    draw_study2_appendix()
    print(f"Wrote regenerated figures to {OUT_DIR}")


if __name__ == "__main__":
    main()
