"""Render the seventeen Phase II figures from saved traces and summaries."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from phase2_proxy import rows

NAMES = ("B0", "B1", "B2", "B3", "B4", "B5")
REAL = ("pedestrians", "riding", "handheld")


def render(root, output):
    dev = json.loads((root / "development/summary.json").read_text(encoding="utf-8"))
    held = json.loads((root / "heldout/summary.json").read_text(encoding="utf-8"))
    real = dict(dev["real"], **held["real"])
    synthetic = held["synthetic"]
    mixed = dev["synthetic"]["mixed"]
    scenarios = [key for key in synthetic if key != "phase1_clean"]
    output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True,
                         "grid.alpha": .19, "figure.dpi": 135})
    palette = ("#36536e", "#008378", "#dc7f50")

    def save(fig, index, label):
        fig.savefig(output / f"{index:02d}_{label}.png", bbox_inches="tight")
        plt.close(fig)

    def plot(x, series, ylabel, title="", xlabel=""):
        fig, ax = plt.subplots(figsize=(8.6, 3.7), layout="constrained")
        width = .76 / len(series)
        pos = np.arange(len(x))
        for i, (name, values) in enumerate(series.items()):
            ax.bar(pos + (i - (len(series) - 1) / 2) * width, values, width,
                   label=name, color=palette[i % len(palette)], alpha=.94 if i < 3 else .6)
        ax.set(xticks=pos, xticklabels=x, ylabel=ylabel, xlabel=xlabel, title=title)
        ax.tick_params(axis="x", rotation=20 if len(x) > 4 else 0)
        if len(series) > 1:
            ax.legend()
        return fig

    traces = {case: {name: rows(root / ("heldout" if case == "handheld" else "development") /
                               case / f"{name}.csv") for name in ("B0", "B5")} for case in REAL}
    labels = [f"{case} {model}" for case in REAL for model in ("B0", "B5")]
    reasons = sorted({reason for case in REAL for model in ("B0", "B5")
                      for reason in real[case][model]["reasons"] if reason != "ok"})
    save(plot(labels, {reason: [real[case][model]["reasons"].get(reason, 0) for case in REAL
                               for model in ("B0", "B5")] for reason in reasons}, "Rejected steps",
              "Rejection reasons on real excerpts"), 1, "fallback_reasons")

    fig, axes = plt.subplots(3, 1, figsize=(8.6, 4.7), sharex=True, layout="constrained")
    for ax, case in zip(axes, REAL):
        for n, name in enumerate(("B0", "B5")):
            indices = [int(row["frame"]) for row in traces[case][name][1:] if row["status"] != "ok"]
            ax.eventplot(indices, lineoffsets=n, colors=palette[n], linelengths=.75)
        ax.set(yticks=(0, 1), yticklabels=("B0", "B5"), title=case)
    axes[-1].set_xlabel("Frame")
    save(fig, 2, "failure_timeline")

    fig, axes = plt.subplots(2, 1, figsize=(8.4, 5), sharex=True, layout="constrained")
    trace = traces["riding"]["B0"][1:]
    for name in ("detected", "forward_valid", "backward_valid", "tracked", "inliers"):
        axes[0].plot([float(row[name]) for row in trace], label=name, lw=1)
    axes[0].legend(ncol=3, fontsize=8)
    axes[0].set_ylabel("Feature count")
    axes[1].plot([float(row["inlier_ratio"]) for row in trace], color=palette[0], label="Inlier ratio")
    axes[1].axhline(.45, color=palette[2], ls="--", label="Gate")
    axes[1].set(xlabel="Step", ylabel="Fraction")
    axes[1].legend()
    save(fig, 3, "tracking_timeline")

    fig, ax = plt.subplots(figsize=(8.2, 3.8), layout="constrained")
    values = [[float(row["coverage"]) for row in traces[case][name][1:]]
              for case in REAL for name in ("B0", "B5")]
    ax.boxplot(values, tick_labels=labels, showfliers=False)
    ax.set_ylabel("Inlier hull / frame area")
    ax.tick_params(axis="x", rotation=20)
    save(fig, 4, "spatial_coverage")

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), layout="constrained")
    for ax, name in zip(axes, ("pedestrians", "riding")):
        ax.imshow(plt.imread(root / "development" / name / "B0_failure.png"))
        ax.set_title(name)
        ax.axis("off")
    save(fig, 5, "optical_flow_failures")

    models = ("translation", "similarity", "affine", "homography")
    sample = ("mixed", "foreground", "parallax")
    save(plot(models, {case: [held["models"][case][model]["truth_rms"] for model in models]
                       for case in sample}, "Background transfer (px RMS)", "Held-out geometric fit"),
         6, "motion_models")
    save(plot(scenarios, {name: [synthetic[case][name]["transfer_px"] for case in scenarios]
                          for name in ("B0", "B2", "B5")}, "Ground-truth transfer (px RMS)"),
         7, "estimation_robustness")
    foreground = ("foreground", "multi_object", "low_texture")
    save(plot(foreground, {name: [synthetic[case][name]["translation_jitter_px"] for case in foreground]
                           for name in ("B0", "B2", "B5")}, "Artificial center jitter (px RMS)"),
         8, "foreground_rejection")
    save(plot(REAL, {name: [np.nan if real[case][name]["proxy"]["center_rms"] is None
                            else real[case][name]["proxy"]["center_rms"] for case in REAL]
                     for name in ("original", "B0", "B5")}, "Common-pair ORB center RMS (source px)"),
         9, "real_proxy")
    save(plot(labels, {"ORB valid": [real[case][name]["proxy"]["valid"] for case in REAL
                                     for name in ("B0", "B5")],
                       "Common pairs": [real[case][name]["proxy"]["common"] for case in REAL
                                        for name in ("B0", "B5")],
                       "Tracker fallbacks": [real[case][name]["fallbacks"] for case in REAL
                                             for name in ("B0", "B5")]}, "Steps of 149"),
         10, "coverage")

    fig, axes = plt.subplots(1, 3, figsize=(10, 3.4), layout="constrained")
    for ax, key, label in zip(axes, ("translation_jitter_px", "trajectory_px", "lag_frames"),
                              ("Jitter (px)", "Path RMS (px)", "Lag (frames)")):
        matrix = [[mixed[f"q{q}_r{r}"][key] for r in (1, 9, 36)] for q in (3, 30, 300)]
        ax.imshow(matrix, cmap="cividis")
        for i, j in np.ndindex(3, 3):
            ax.text(j, i, f"{matrix[i][j]:.2g}", ha="center", va="center",
                    color="white", bbox={"facecolor": "#181f2d", "alpha": .62, "edgecolor": "none"})
        ax.set(xticks=range(3), xticklabels=(1, 9, 36), yticks=range(3), yticklabels=(3, 30, 300),
               xlabel="R", ylabel="Q density", title=label)
        ax.grid(False)
    save(fig, 11, "kalman_sensitivity")

    filters = ("causal_average", "ema", "kalman", "adaptive_kalman", "lag_1", "lag_3",
               "lag_5", "gaussian")
    for index, key, label in ((12, "lag_frames", "Measured tracking lag (frames)"),
                              (13, "lookahead_ms", "Algorithm look-ahead (ms)")):
        fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
        for n, name in enumerate(filters):
            ax.scatter(mixed[name][key], mixed[name]["translation_jitter_px"],
                       color=palette[n % 3], marker=("o", "s", "^")[n // 3], label=name)
        ax.set(xlabel=label, ylabel="Residual center jitter (px RMS)")
        ax.legend(ncol=2, fontsize=8)
        save(fig, index, "stability_lag" if index == 12 else "stability_lookahead")

    fig, ax = plt.subplots(figsize=(7.5, 3.6), layout="constrained")
    for sigma in (1, 2, 4, 8, 14):
        value = mixed[f"safe_{sigma}"]
        x, y = 100 * value["retained_area"], value["translation_jitter_px"]
        ax.scatter(x, y, color=palette[1])
        ax.annotate(f"σ={sigma}", (x, y), xytext=(4, 5), textcoords="offset points")
    ax.set(xlabel="Retained area (%)", ylabel="Residual center jitter (px RMS)",
           title="Separate sequence-wide safe-crop sweep")
    save(fig, 14, "stability_fov")

    save(plot(NAMES, {case: [real[case][name]["mean_ms"] for name in NAMES] for case in REAL},
              "Mean timed algorithm work (ms/frame)"), 15, "runtime")
    save(plot(NAMES, {case: [synthetic[case][name]["translation_jitter_px"] for name in NAMES]
                      for case in ("foreground", "parallax", "mixed")}, "Center jitter (px RMS)"),
         16, "ablation")
    save(plot(scenarios, {name: [synthetic[case][name]["trajectory_px"] for case in scenarios]
                          for name in ("B0", "B5")}, "Intended-path error (px RMS)"),
         17, "heldout")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render(args.root, args.output)
