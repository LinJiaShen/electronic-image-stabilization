"""Generate the portfolio figures from a completed experiment directory."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from evaluate_stabilization import evaluate

METHODS = ("original", "average", "gaussian", "kalman")
COLORS = ("#6a7383", "#cc7941", "#208078", "#4263a2")


def render(root, output):
    output.mkdir(parents=True, exist_ok=True)
    stats = json.loads((root / "summary.json").read_text(encoding="utf-8"))
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True,
                         "grid.alpha": .18, "figure.dpi": 125})

    def save(fig, number, name):
        fig.savefig(output / f"{number:02d}_{name}.png", bbox_inches="tight", dpi=135)
        plt.close(fig)

    combined = {m: evaluate(root / "combined/truth.json", root / f"combined/{m}.csv")[1]
                for m in METHODS}
    raw = combined["original"]
    t = np.arange(len(raw["center"])) / 30

    fig, ax = plt.subplots(figsize=(10, 2.8))
    ax.axis("off")
    labels = ("Decode", "Shi–Tomasi\nLK tracking", "RANSAC fit\npose composition",
              "Trajectory\nsmoother", "Correct, zoom\nand warp", "Video + CSV")
    for i, label in enumerate(labels):
        x = .08 + i * .165
        ax.text(x, .67, label, ha="center", va="center", color="white",
                bbox={"boxstyle": "round,pad=.6", "facecolor": "#254a62", "edgecolor": "none"})
        if i:
            ax.annotate("", (x - .066, .67), (x - .103, .67),
                        arrowprops={"arrowstyle": "->", "color": "#42637b"})
    ax.text(.50, .22, "Independent fixture truth + telemetry → geometric and spectral evaluation",
            ha="center", color="#254a62")
    save(fig, 1, "architecture")

    for number, case, title in ((2, "combined", "Forward–backward LK tracks"),
                                (3, "occlusion", "RANSAC consensus with moving occluder")):
        fig, ax = plt.subplots(figsize=(7, 5.4))
        ax.imshow(plt.imread(root / case / "gaussian_tracks.png"))
        ax.set_title(title)
        ax.set_xlabel("Green · inlier    Red · RANSAC outlier    Gold cross · rejected LK")
        ax.set_xticks([])
        ax.set_yticks([])
        save(fig, number, "tracking" if number == 2 else "ransac")

    fig, axes = plt.subplots(2, 2, figsize=(9, 5), sharex=True, layout="constrained")
    for ax, key, unit in zip(axes.flat, ("transfer", "translation_error", "rotation_error", "scale_error"),
                             ("Transfer RMS, px", "Translation error, px", "Rotation error, °",
                              "Scale error, ratio")):
        series = raw[key]
        ax.plot(t[1:], np.sqrt(np.mean(series ** 2, axis=1)) if series.ndim > 1 else series,
                color=COLORS[2])
        ax.set_ylabel(unit)
        ax.set_xlabel("Time (s)")
    save(fig, 4, "estimation_accuracy")

    fig, axes = plt.subplots(2, 2, figsize=(10, 5), sharex=True, layout="constrained")
    for ax, key, unit in zip(axes.flat, ("x", "y", "theta", "log_scale"),
                             ("Origin x (px)", "Origin y (px)", "Rotation (rad)", "Log scale")):
        for method, color in zip(METHODS, COLORS):
            name = key if method == "original" else f"target_{key}"
            ax.plot(t, [float(row[name]) for row in combined[method]["rows"]],
                    label=method, color=color, lw=1)
        ax.set_ylabel(unit)
        ax.set_xlabel("Time (s)")
    axes[0, 0].legend(ncol=2, fontsize=8)
    save(fig, 5, "trajectory")

    fig, axes = plt.subplots(1, 3, figsize=(10, 3.2), layout="constrained")
    for ax, key, title in zip(axes, ("translation_jitter_px", "rotation_jitter_deg", "trajectory_px"),
                              ("Translation jitter (px RMS)", "Rotation jitter (° RMS)",
                               "Position error (px RMS)")):
        ax.bar(METHODS, [stats[f"combined/{name}"][key] for name in METHODS], color=COLORS)
        ax.tick_params(axis="x", rotation=28)
        ax.set_title(title)
    save(fig, 6, "method_comparison")

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.7), layout="constrained")
    for ax, values, title in zip(
            axes,
            ([np.linalg.norm(np.diff(combined[m]["residual"], axis=0), axis=1) for m in METHODS],
             [np.diff(combined[m]["rotation"]) for m in METHODS]),
            ("Residual center step (px)", "Residual angle step (°)")):
        ax.boxplot(values, tick_labels=METHODS, showfliers=True)
        ax.set_ylabel(title)
    save(fig, 7, "residual_distribution")

    fig, ax = plt.subplots(figsize=(8, 3.8), layout="constrained")
    for method, color in zip(METHODS, COLORS):
        data = combined[method]
        ax.semilogy(data["frequency"][1:], np.maximum(data["power"][1:].sum(axis=1), 1e-8),
                    color=color, label=method)
    ax.axvspan(3, 15, alpha=.08, color="#cc7941")
    ax.set(xlabel="Frequency (Hz)", ylabel="Center displacement power (px²/bin)")
    ax.legend()
    save(fig, 8, "spectrum")

    fig, axes = plt.subplots(1, 3, figsize=(10, 3.1), layout="constrained")
    for ax, key, title in zip(axes, ("trajectory_px", "high_power_px2", "lag_frames"),
                              ("Position RMS (px)", "High-band power (px²)", "Best shift (frames)")):
        grid = [[stats[f"combined/k_{q}_{r}"][key] for r in (1, 9, 36)] for q in (3, 30, 300)]
        ax.imshow(grid, cmap="cividis")
        for i, row in enumerate(grid):
            for j, value in enumerate(row):
                ax.text(j, i, f"{value:.2g}", color="white" if value <= np.mean(grid) else "black",
                        ha="center", va="center")
        ax.set(xticks=range(3), xticklabels=(1, 9, 36), yticks=range(3),
               yticklabels=(3, 30, 300), xlabel="R", ylabel="Q density", title=title)
        ax.grid(False)
    save(fig, 9, "kalman_sensitivity")

    fig, ax = plt.subplots(figsize=(7, 3.8), layout="constrained")
    sigmas = (1, 2, 4, 8, 14)
    safe = [stats[f"combined/safe_{sigma}"] for sigma in sigmas]
    area = [100 * row["retained_area"] for row in safe]
    jitter = [row["translation_jitter_px"] for row in safe]
    ax.plot(area, jitter, "o-", color=COLORS[2])
    for x, y, sigma in zip(area, jitter, sigmas):
        ax.annotate(f"σ {sigma}", (x, y), xytext=(4, 7), textcoords="offset points")
    ax.set(xlabel="Retained area with sequence-wide safe zoom (%)", ylabel="Residual jitter (px RMS)")
    save(fig, 10, "field_of_view")

    fig, ax = plt.subplots(figsize=(8, 3.6), layout="constrained")
    data = combined["gaussian"]["rows"]
    for key, label, color in (("required_zoom", "Minimum safe zoom", COLORS[2]),
                              ("zoom", "Applied fixed zoom", COLORS[1])):
        ax.plot(t, [float(row[key]) for row in data], label=label, color=color)
    ax.set(xlabel="Time (s)", ylabel="Linear zoom factor")
    ax.legend()
    save(fig, 11, "zoom_timeline")

    cases = ("flat", "blur", "blur_2", "occlusion", "exposure", "exposure_1.5",
             "noise", "noise_2", "shake_0.5", "shake_2", "impulse")
    fig, ax = plt.subplots(figsize=(9, 4), layout="constrained")
    ax.bar(cases, [stats[f"{case}/gaussian"]["transfer_px"] for case in cases], color=COLORS[2])
    ax.tick_params(axis="x", rotation=35)
    ax.set(ylabel="Pairwise point-transfer error (px RMS)")
    save(fig, 12, "robustness")

    reps = [stats[f"640x480/repeat_{i}"] for i in range(1, 4)]
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.7), layout="constrained")
    keys = list(reps[0]["stages"])
    axes[0].barh([key.removesuffix("_ms") for key in keys],
                 [np.median([row["stages"][key] for row in reps]) for key in keys], color=COLORS[2])
    axes[0].set_xlabel("Median run mean (ms)")
    axes[1].bar(("P50", "P95", "P99", "Max"),
                [np.median([row[f"{key}_ms"] for row in reps])
                 for key in ("p50", "p95", "p99", "max")], color=COLORS[3])
    axes[1].set_ylabel("Algorithm frame time (ms)")
    save(fig, 13, "runtime_breakdown")

    fig, axes = plt.subplots(1, 2, figsize=(8, 3.5), layout="constrained")
    for case in ("640x480", "1280x720", "1920x1080"):
        rows = [stats[f"{case}/repeat_{i}"] for i in range(1, 4)]
        for ax, key in zip(axes, ("mean_ms", "algorithm_fps")):
            values = [row[key] for row in rows]
            ax.errorbar(case, np.median(values),
                        yerr=[[np.median(values) - min(values)], [max(values) - np.median(values)]],
                        color=COLORS[3], fmt="o", capsize=5)
    axes[0].set_ylabel("Mean algorithm time (ms/frame)")
    axes[1].set_ylabel("Algorithm throughput (frames/s)")
    save(fig, 14, "resolution_scaling")

    fig, axes = plt.subplots(2, 1, figsize=(8, 5), layout="constrained", sharex=True)
    for ax, case in zip(axes, ("flat", "impulse")):
        _, series = evaluate(root / case / "truth.json", root / case / "gaussian.csv")
        steps = np.arange(1, len(series["rows"])) / 30
        score = np.sqrt(np.mean(series["transfer"] ** 2, axis=1))
        failures = np.array([row["status"] != "ok" for row in series["rows"][1:]])
        ax.plot(steps, score, color=COLORS[2])
        ax.scatter(steps[failures], score[failures], color=COLORS[1], s=10, label="Fallback")
        ax.set(ylabel="Transfer RMS (px)", title="No usable corners" if case == "flat"
               else "Large displacement exceeds reliable LK matching")
        ax.legend()
    axes[-1].set_xlabel("Time (s)")
    save(fig, 15, "failure_cases")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiments", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render(args.experiments, args.output)
