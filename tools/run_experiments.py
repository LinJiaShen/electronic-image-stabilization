"""Reproduce paired quality runs, sensitivity sweeps, profiling and demo media."""

import argparse
import json
import platform
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np
import psutil

from evaluate_stabilization import evaluate
from generate_synthetic_video import generate, writer

METHODS = ("original", "average", "gaussian", "kalman")


def invoke(command):
    start = time.perf_counter()
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as process:
        observed = psutil.Process(process.pid)
        sampled_peak, cpu_seconds = 0, 0
        while process.poll() is None:
            try:
                memory = observed.memory_info()
                sampled_peak = max(sampled_peak, getattr(memory, "peak_wset", memory.rss))
                cpu = observed.cpu_times()
                cpu_seconds = cpu.user + cpu.system
            except psutil.NoSuchProcess:
                break
            time.sleep(.02)
        stdout, _ = process.communicate()
        if process.returncode:
            raise subprocess.CalledProcessError(process.returncode, command, stdout)
    elapsed = time.perf_counter() - start
    return dict(stdout=stdout.strip(), elapsed_s=elapsed, peak_rss_bytes=sampled_peak,
                cpu_percent_one_core=100 * cpu_seconds / elapsed)


def demo(directory, output, stats):
    captures = [cv2.VideoCapture(str(directory / name))
                for name in ("input.avi", "gaussian.avi", "reference.avi")]
    fps = captures[0].get(cv2.CAP_PROP_FPS)
    handle = writer(output, fps, (960, 264))
    try:
        for row in stats["rows"]:
            panels = []
            for capture, name in zip(captures, ("Shaken input", "Gaussian", "Intended reference")):
                valid, image = capture.read()
                if not valid:
                    raise ValueError("A demo stream ended early")
                panel = cv2.copyMakeBorder(cv2.resize(image, (320, 240)), 24, 0, 0, 0,
                                           cv2.BORDER_CONSTANT, value=(31, 27, 23))
                label = f"{name}  |  {row['frame']}"
                if name == "Gaussian":
                    stages = sum(float(row[key]) for key in ("detect_ms", "track_ms", "estimate_ms",
                                                              "warp_ms", "compose_ms", "smooth_ms",
                                                              "border_ms"))
                    label = f"{label}  {row['status']}  {row['inliers']} inliers  {stages:.1f} ms"
                cv2.putText(panel, label, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, .39,
                            (245, 245, 245), 1, cv2.LINE_AA)
                panels.append(panel)
            combined = np.hstack(panels)
            if int(row["frame"]) == 27:
                cv2.imwrite(str(output.with_suffix(".jpg")), combined)
            handle.write(combined)
    finally:
        handle.release()
        for capture in captures:
            capture.release()


def run(exe, root, quick=False):
    root.mkdir(parents=True, exist_ok=True)
    cv2.setNumThreads(1)
    repo = Path(__file__).resolve().parents[1]
    revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, text=True,
                              capture_output=True, check=False)
    manifest = dict(revision=revision.stdout.strip() or None, platform=platform.platform(),
                    processor=platform.processor(), physical_cores=psutil.cpu_count(logical=False),
                    logical_cores=psutil.cpu_count(), python=platform.python_version(),
                    python_opencv=cv2.__version__, opencv_threads=1, jobs={},
                    warmup="One full run excluded from aggregates per resolution. Timed runs include frame zero.",
                    rss="20 ms process sampling, Windows uses peak working set when available",
                    cpu="Sampled child cumulative CPU time divided by wall time, one core = 100%")
    records = {}
    details = {}

    def execute(case, label, method="gaussian", zoom="1.12", encode=False, visualize=False, **options):
        directory = root / case
        metrics = directory / f"{label}.csv"
        command = [str(exe), "--input", str(directory / "input.avi"), "--metrics", str(metrics),
                   "--method", method, "--zoom", str(zoom), "--threads", "1"]
        if encode:
            command += ["--output", str(directory / f"{label}.avi")]
        else:
            command += ["--benchmark", "yes"]
        if visualize:
            command += ["--visualization", str(directory / label)]
        for key, value in options.items():
            command += [f"--{key}", str(value)]
        process = invoke(command)
        stats, series = evaluate(directory / "truth.json", metrics)
        name = f"{case}/{label}"
        manifest["jobs"][name] = dict(command=["<stabilize_video>", *command[1:]], **process)
        records[name] = stats
        details[name] = series
        print(f"{name:25} {stats['failures']:3} fallbacks  {stats['translation_jitter_px']:7.3f} px",
              flush=True)

    generate(root / "combined", frames=45 if quick else 150, reference=True)
    for method in METHODS:
        execute("combined", method, method, zoom=1 if method == "original" else 1.12,
                encode=method == "gaussian", visualize=method == "gaussian")
    demo(root / "combined", root / "demo_synthetic.avi", details["combined/gaussian"])
    if not quick:
        for case in ("translation", "rotation", "pan", "zoom", "impulse", "flat",
                     "occlusion", "blur", "exposure", "noise"):
            generate(root / case, case=case, frames=120)
            execute(case, "gaussian", visualize=case == "occlusion")
        for factor, case, value in (("shake", "combined", .5), ("shake", "combined", 2),
                                    ("blur", "blur", 2), ("noise", "noise", 2),
                                    ("exposure", "exposure", 1.5)):
            label = f"{factor}_{value:g}"
            settings = {"strength" if factor == "shake" else "severity": value}
            generate(root / label, case=case, frames=120, **settings)
            execute(label, "gaussian")
        for q in (3, 30, 300):
            for r in (1, 9, 36):
                execute("combined", f"k_{q}_{r}", method="kalman", q=q, r=r)
        for sigma in (1, 2, 4, 8, 14):
            execute("combined", f"safe_{sigma}", zoom="safe", sigma=sigma, radius=20)
        execute("combined", "nearest", interpolation="nearest", encode=True)
        execute("translation", "translation_model", model="translation")
        for width, height in ((640, 480), (1280, 720), (1920, 1080)):
            case = f"{width}x{height}"
            generate(root / case, width=width, height=height, frames=120)
            execute(case, "warmup")
            for repeat in range(1, 4):
                execute(case, f"repeat_{repeat}")
    (root / "summary.json").write_text(json.dumps(records, indent=2, allow_nan=False), encoding="utf-8")
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    run(args.exe.resolve(), args.directory, args.quick)
