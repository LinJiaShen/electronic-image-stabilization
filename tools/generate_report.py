"""Render a Markdown benchmark report from the saved experiment measurements."""

import argparse
import json
from pathlib import Path
from statistics import median


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def generate(experiments, real):
    stats = load(experiments / "summary.json")
    manifest = load(experiments / "manifest.json")
    image = load(experiments / "image_quality.json")
    lines = [
        "# Benchmark report", "",
        f"Measured source commit `{manifest['revision']}`. "
        f"Platform `{manifest['platform']}`. Run protocol in "
        "[benchmark methodology](docs/benchmark_methodology.md).", "",
        "## Combined synthetic fixture", "",
        "| Method | Center jitter (px RMS) | Angle jitter (° RMS) | Position error (px RMS) "
        "| High-band power (px²) | Intended low-band power (%) | Look-ahead (ms) | Retained area (%) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name in ("original", "average", "gaussian", "kalman"):
        row = stats[f"combined/{name}"]
        lines.append(f"| {name} | {row['translation_jitter_px']:.3f} | "
                     f"{row['rotation_jitter_deg']:.4f} | {row['trajectory_px']:.3f} | "
                     f"{row['high_power_px2']:.2f} | {100 * row['low_power_ratio']:.1f} | "
                     f"{row['lookahead_ms']:.1f} | {100 * row['retained_area']:.1f} |")
    row = stats["combined/gaussian"]
    lines += [
        "",
        f"The common similarity estimator had {row['transfer_px']:.4f} px transfer RMS, "
        f"{row['translation_error_px']:.4f} px origin-translation RMS, "
        f"{row['rotation_error_deg']:.5f}° rotation RMS, and {row['scale_error']:.6f} scale RMS. "
        f"Mean inlier ratio was {row['inlier_ratio']:.1%} with {row['failures']} fallbacks. "
        "All four configurations had zero invalid output area on the comparison clip.",
        "",
        f"The default Kalman estimate lagged intended pan by "
        f"{stats['combined/kalman']['lag_frames']} frames under the overlap-shift proxy. "
        f"Gaussian scale trajectory RMS was {row['scale_trajectory_error']:.5f} in scale-ratio units.",
        "",
        "## Safe zoom and interpolation", "",
        "| Gaussian σ (frames) | Safe zoom | Retained area (%) | Center jitter (px RMS) | Border frames |",
        "|---:|---:|---:|---:|---:|",
    ]
    for sigma in (1, 2, 4, 8, 14):
        row = stats[f"combined/safe_{sigma}"]
        lines.append(f"| {sigma} | {row['zoom']:.4f} | {100 * row['retained_area']:.2f} | "
                     f"{row['translation_jitter_px']:.3f} | {row['border_frames']} |")
    lines += ["", "| Interpolation | Mean PSNR (dB) | Mean SSIM |", "|---|---:|---:|"]
    for name, key in (("Bilinear", "gaussian"), ("Nearest", "nearest")):
        row = image[key]
        lines.append(f"| {name} | {row['mean_psnr_db']:.2f} | {row['mean_ssim']:.3f} |")
    lines += [
        "", "## Robustness", "",
        "| Case | Transfer RMS (px) | Center jitter (px RMS) | Fallbacks / steps |",
        "|---|---:|---:|---:|",
    ]
    for case in ("translation", "rotation", "pan", "zoom", "impulse", "flat", "occlusion", "blur",
                 "blur_2", "exposure", "exposure_1.5", "noise", "noise_2", "shake_0.5", "shake_2"):
        row = stats[f"{case}/gaussian"]
        lines.append(f"| {case} | {row['transfer_px']:.3f} | {row['translation_jitter_px']:.3f} | "
                     f"{row['failures']} / {row['frames'] - 1} |")
    lines += [
        "", "## Runtime across resolutions", "",
        "Median across three timed repetitions after a full warm-up per resolution. "
        "Peak RSS is the maximum observed across repetitions.",
        "",
        "| Frame size | Mean (ms) | P50 | P95 | P99 | Max | Algorithm FPS | Wall FPS "
        "| Decode (ms/frame) | CPU (% of one core) | Peak RSS (MiB) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for resolution in ("640x480", "1280x720", "1920x1080"):
        names = [f"{resolution}/repeat_{i}" for i in range(1, 4)]
        timing = [stats[key] for key in names]
        processes = [manifest["jobs"][key] for key in names]
        wall = median([120 / value["elapsed_s"] for value in processes])
        cpu = median([value["cpu_percent_one_core"] for value in processes])
        rss = max(value["peak_rss_bytes"] for value in processes) / 2 ** 20
        keys = ("mean_ms", "p50_ms", "p95_ms", "p99_ms", "max_ms", "algorithm_fps")
        metrics = " | ".join(f"{median(row[key] for row in timing):.2f}" for key in keys)
        decode = median(row["decode_ms"] for row in timing)
        lines.append(f"| {resolution} | {metrics} | {wall:.2f} | {decode:.2f} | {cpu:.0f} | {rss:.1f} |")
    lines += [
        "", "## Real-video proxy", "",
        "| Source | Paired steps / 149 | Fallbacks / 149 | Original center RMS (px) "
        "| Gaussian center RMS (px) | Original angle RMS (°) | Gaussian angle RMS (°) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, row in load(real).items():
        left, right = row["proxy"]
        lines.append(f"| {name} | {row['paired_steps']} | {row['fallback']} | "
                     f"{left['center_step_rms_px']:.2f} | {right['center_step_rms_px']:.2f} | "
                     f"{left['angle_step_rms_deg']:.3f} | {right['angle_step_rms_deg']:.3f} |")
    lines += [
        "",
        "The apparent-motion proxy increased on both excerpts. The static-camera pedestrian clip "
        "contains large moving foreground objects. The riding clip has forward motion and multiple "
        "depths, with frequent fallback and low paired support. See "
        "[experiment design](docs/experiment_design.md) for proxy caveats and "
        "[attribution](ATTRIBUTION.md) for licenses.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiments", type=Path)
    parser.add_argument("real_summary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(generate(args.experiments, args.real_summary), encoding="utf-8")
