"""Summarize measured Phase II artifacts and verify frozen baseline equivalence."""

import argparse
import json
from pathlib import Path

import numpy as np

from phase2_proxy import rows

ABLATIONS = ("B0", "B1", "B2", "B3", "B4", "B5")
FILTERS = ("causal_average", "ema", "kalman", "adaptive_kalman", "lag_1", "lag_3",
           "lag_5", "gaussian")


def verify_baseline(root):
    fields = ("dx", "dy", "dtheta", "dlog_scale", "correction_x", "correction_y",
              "correction_theta", "correction_log_scale")
    result = {}
    for split, case in (("development", "pedestrians"), ("development", "riding"),
                        ("heldout", "phase1_clean")):
        a, b = [rows(root / split / case / f"{name}.csv") for name in ("frozen", "B0")]
        if len(a) != len(b) or [row["status"] for row in a] != [row["status"] for row in b]:
            raise ValueError(f"Frozen fallback mismatch on {case}")
        left, right = [np.array([[float(row[key]) for key in fields] for row in data])
                       for data in (a, b)]
        delta = float(np.max(np.abs(left - right)))
        if delta > 1e-8:
            raise ValueError(f"Frozen geometry mismatch on {case}: {delta}")
        result[case] = (len(a), delta)
    return result


def build(root, output):
    def read(split):
        return json.loads((root / split / "summary.json").read_text(encoding="utf-8"))

    dev, held = read("development"), read("heldout")
    synthetic = held["synthetic"]
    lines = ["# Phase II benchmark report", "",
             "Timing is measured algorithm-stage work on the Phase I Windows host with one OpenCV "
             "thread. Decode, encode, grayscale conversion and telemetry I/O are excluded. "
             "Development and held-out numerical records are stored in benchmarks/phase2.", "",
             "## Phase I reproduction", "",
             "| Fixture | Frames | Largest absolute B0 vs frozen coefficient difference |",
             "|---|---:|---:|"]
    for case, (frames, delta) in verify_baseline(root).items():
        lines.append(f"| {case} | {frames} | {delta:.2g} |")
    clean = synthetic["phase1_clean"]
    lines += ["", f"Clean fixture transfer RMS was {clean['B0']['transfer_px']:.6f} px for B0 "
              f"and {clean['B5']['transfer_px']:.6f} px for B5. Fallbacks were "
              f"{clean['B0']['fallbacks']} and {clean['B5']['fallbacks']}. The acceptance threshold "
              "is max(0.025 px, twice B0) with no extra fallbacks.", "",
              "## Held-out synthetic ablation", "",
              "Each cell gives center jitter in px RMS and fallback count. Every interval is included.", "",
              "| Fixture | " + " | ".join(ABLATIONS) + " |",
              "|---|" + "---:|" * len(ABLATIONS)]
    for case, data in synthetic.items():
        if case == "phase1_clean":
            continue
        values = [f"{data[m]['translation_jitter_px']:.3f} / {data[m]['fallbacks']}" for m in ABLATIONS]
        lines.append(f"| {case} | " + " | ".join(values) + " |")
    lines += ["", "### Geometric accuracy and output fidelity", "",
              "| Fixture | Transfer B0 → B2 (px RMS) | Path B0 → B5 (px RMS) | "
              "Rotation jitter B0 → B5 (° RMS) | B5 edge frames | Invalid area B0 → B5 |",
              "|---|---:|---:|---:|---:|---:|"]
    for case, data in synthetic.items():
        a, geom, b = (data[key] for key in ("B0", "B2", "B5")) if "B2" in data else (
            data["B0"], data["B5"], data["B5"])
        lines.append(f"| {case} | {a['transfer_px']:.3f} → {geom['transfer_px']:.3f} | "
                     f"{a['trajectory_px']:.3f} → {b['trajectory_px']:.3f} | "
                     f"{a['rotation_jitter_deg']:.3f} → {b['rotation_jitter_deg']:.3f} | "
                     f"{b['edge_frames']} | {a['invalid_area']:.3%} → {b['invalid_area']:.3%} |")
    lines += ["", "## Real-video evaluation", "",
              "All methods use the same 1.12× crop (79.7% area). RMS uses only common valid ORB pairs "
              "across all seven runs per clip, in source pixel units. Frame-pair coverage and "
              "fallbacks are counted over the full interval.", "",
              "| Clip | Variant | ORB valid / 149 | Common / 149 | Center RMS | "
              "Center acceleration RMS | Angle RMS (°) | Fallbacks | P95 ms |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|"]

    def num(value):
        return "—" if value is None else f"{value:.3f}"

    for case, data in dict(dev["real"], **held["real"]).items():
        for name in ("original", *ABLATIONS):
            stats = data[name]
            score = stats["proxy"]
            lines.append(f"| {case} | {name} | {score['valid']} | {score['common']} | "
                         f"{num(score['center_rms'])} | {num(score['center_acceleration'])} | "
                         f"{num(score['angle_rms'])} | {stats['fallbacks']} | {stats['p95_ms']:.2f} |")
    lines += ["", "## Equal-latency temporal comparison", "",
              "All rows use the same baseline estimates and fixed 79.7% area. Group comparisons "
              "by the measured look-ahead column. Lag is the shift minimizing intended-path "
              "RMS over overlapping frames.", "",
              "| Filter | Look-ahead (ms) | Lag (frames) | Center jitter (px) | Angle jitter (°) | "
              "Path RMS (px) | High band (px²) | Low power / intended | P95 work (ms) |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name in FILTERS:
        s = dev["synthetic"]["mixed"][name]
        lines.append(f"| {name} | {s['lookahead_ms']:.1f} | {s['lag_frames']} | "
                     f"{s['translation_jitter_px']:.3f} | {s['rotation_jitter_deg']:.3f} | "
                     f"{s['trajectory_px']:.3f} | {s['high_power_px2']:.3f} | "
                     f"{s['low_power_ratio']:.3f} | {s['p95_ms']:.2f} |")
    lines += ["", "## Motion model validation", "",
              "All model fits use B0 LK observations, with interleaved tiles held out. "
              "Correspondence residuals include foreground points and individual distances "
              "are capped at 50 px before calculating RMS. Background point transfer "
              "uses independent synthetic truth. Neither fitted residual nor held-out image "
              "correspondence residual alone identifies the camera.", "",
              "| Fixture | Model | DOF | Truth RMS (px) | Held-out RMS / diagonal | "
              "Held-out points | Invalid fits |", "|---|---|---:|---:|---:|---:|---:|"]
    for case in ("mixed", "foreground", "parallax"):
        for name, s in held["models"][case].items():
            normalized = s["normalized_holdout_rms"]
            ratio = "—" if normalized is None else f"{normalized:.6f}"
            lines.append(f"| {case} | {name} | {s['dof']} | {s['truth_rms']:.3f} | "
                         f"{ratio} | {s['holdout_count']} | {s['failures']} |")
    frontend_path = root / "development/frontends.json"
    if frontend_path.is_file():
        lines += ["", "## Isolated tracking frontend experiments", "",
                  "Development-only pairwise fits on the first 64 steps, with separate Python "
                  "instrumentation. Each invalid fit is scored as identity.", "",
                  "| Fixture | Frontend | Transfer RMS (px) | Candidates | Fallbacks | ORB recoveries |",
                  "|---|---|---:|---:|---:|---:|"]
        for case, variants in json.loads(frontend_path.read_text(encoding="utf-8")).items():
            for name, s in variants.items():
                lines.append(f"| {case} | {name} | {s['transfer_rms']:.3f} | {s['candidates']:.1f} | "
                             f"{s['fallbacks']} | {s['recovered']} |")
    output.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.root, args.output)
