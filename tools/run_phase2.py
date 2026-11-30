"""Run predefined Phase II ablations into a new research artifact directory."""

import argparse
import collections
import json
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np

from evaluate_real_video import fixture as real_fixture
from evaluate_stabilization import STAGES, evaluate
from phase2_fixtures import CASES, generate, handheld
from phase2_models import compare
from phase2_proxy import demo, proxy, rows, summary

ABLATIONS = {
    "B0": {},
    "B1": {"tracking": "wide"},
    "B2": {"geometry": "edge"},
    "B3": {"confidence": "yes"},
    "B4": {"method": "fixed_lag", "lag": 3},
    "B5": {"geometry": "edge", "confidence": "yes"},
}
FILTERS = {name: {"method": name} for name in ("causal_average", "ema", "kalman",
                                               "adaptive_kalman", "gaussian")}
FILTERS.update({f"lag_{lag}": {"method": "fixed_lag", "lag": lag} for lag in (1, 3, 5)})
SWEEP = {f"q{q}_r{r}": {"method": "kalman", "q": q, "r": r}
         for q in (3, 30, 300) for r in (1, 9, 36)}


def run(exe, root, split, phase1, baseline_exe):
    cv2.setNumThreads(1)
    cv2.setRNGSeed(42)
    root.mkdir(parents=True, exist_ok=True)
    out = dict(split=split, synthetic={}, real={}, models={}, commands={})
    project = Path(__file__).resolve().parents[1]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=project, text=True).strip()
    out["commit"] = commit
    out["working_tree_modified"] = bool(subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=no"], cwd=project, text=True).strip())

    def execute(folder, label, options, encode=False, diagnose=False, executable=exe):
        cmd = [str(executable), "--input", str(folder / "input.avi"),
               "--metrics", str(folder / f"{label}.csv")]
        if encode:
            cmd.extend(["--output", str(folder / f"{label}.avi")])
        else:
            cmd.extend(["--benchmark", "yes"])
        if diagnose:
            cmd.extend(["--visualization", str(folder / label), "--matches",
                        str(folder / "matches.csv")])
        for name, value in options.items():
            cmd.extend([f"--{name}", str(value)])
        start = time.perf_counter()
        completed = subprocess.run(cmd, check=True, capture_output=True, text=True)
        telemetry = rows(folder / f"{label}.csv")
        if not telemetry:
            raise ValueError("Missing frame diagnostics")
        out["commands"][f"{folder.name}/{label}"] = {
            "args": ["<phase1>" if executable == baseline_exe else "<phase2>", *cmd[1:]],
            "wall_s": time.perf_counter() - start, "stdout": completed.stdout.strip(),
        }
        total = [sum(float(row[key]) for key in STAGES) for row in telemetry]
        diagnostics = dict(
            reasons=dict(collections.Counter(row["status"] for row in telemetry[1:])),
            edge_frames=sum(row.get("fit") == "edge" for row in telemetry),
            mean_fit_coverage=float(np.mean([float(row["coverage"]) for row in telemetry[1:]])),
            invalid_area=float(np.mean([float(row["invalid_area"]) for row in telemetry])),
            mean_ms=float(np.mean(total)), p95_ms=float(np.percentile(total, 95)),
            fallbacks=sum(row["status"] != "ok" for row in telemetry[1:]))
        if (folder / "truth.json").is_file():
            diagnostics.update(evaluate(folder / "truth.json", folder / f"{label}.csv")[0])
        print(f"{folder.name:15} {label:14} {diagnostics['fallbacks']:3} fallback", flush=True)
        return diagnostics

    selected = CASES if split == "heldout" else ("foreground", "low_texture", "parallax", "mixed",
                                                 "abrupt", "clipping", "cut")
    for case in selected:
        directory = root / case
        generate(directory, case, 451 if split == "heldout" else 101)
        out["synthetic"][case] = {}
        for name, kwargs in ABLATIONS.items():
            encode = split == "heldout" and case == "foreground" and name in ("B0", "B5")
            out["synthetic"][case][name] = execute(directory, name, kwargs, encode, name == "B0")
        out["models"][case] = compare(directory)
        if split == "heldout" and case == "foreground":
            execute(directory, "original", {"method": "original"}, True)
            demo(directory, ("original", "B0", "B5"))
    if split == "development":
        folder = root / "mixed"
        for name, kwargs in {**FILTERS, **SWEEP,
                             **{f"safe_{sigma}": {"zoom": "safe", "sigma": sigma, "radius": 20}
                                for sigma in (1, 2, 4, 8, 14)}}.items():
            out["synthetic"]["mixed"][name] = execute(folder, name, kwargs)
        for case in ("abrupt", "foreground"):
            for name, kwargs in {"fb_strict": {"fb": .7}, "fb_wide": {"fb": 2},
                                 "dense": {"separation": 8}, "sparse": {"separation": 18}}.items():
                out["synthetic"][case][name] = execute(root / case, name, kwargs)
    if split == "heldout":
        folder = root / "phase1_clean"
        folder.mkdir(exist_ok=True)
        for name in ("input.avi", "truth.json"):
            (folder / name).write_bytes((phase1 / "experiments" / "combined" / name).read_bytes())
        out["synthetic"]["phase1_clean"] = {name: execute(folder, name, ABLATIONS[name])
                                             for name in ("B0", "B5")}
        if baseline_exe:
            out["synthetic"]["phase1_clean"]["frozen"] = execute(folder, "frozen", {},
                                                                  executable=baseline_exe)
    cases = ("pedestrians", "riding") if split == "development" else ("handheld",)
    for case in cases:
        folder = root / case
        folder.mkdir(exist_ok=True)
        if case == "handheld":
            handheld(folder)
        else:
            original = phase1 / "real" / case / "input.avi"
            if original.is_file():
                (folder / "input.avi").write_bytes(original.read_bytes())
            else:
                real_fixture(folder, case)
        proxies = {}
        out["real"][case] = {}
        configs = {"original": {"method": "original"}, **ABLATIONS}
        for name, kwargs in configs.items():
            stats = execute(folder, name, kwargs, True, name == "B0")
            out["real"][case][name] = stats
            proxies[name] = proxy(folder / f"{name}.avi", folder / f"{name}.csv", case)
        for name, record in summary(proxies).items():
            out["real"][case][name]["proxy"] = record
        if baseline_exe and case != "handheld":
            out["real"][case]["frozen"] = execute(folder, "frozen", {}, executable=baseline_exe)
        demo(folder, ("original", "B0", "B5"))
    (root / "summary.json").write_text(json.dumps(out, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("split", choices=("development", "heldout"))
    parser.add_argument("--phase1", type=Path, default=Path("artifacts"))
    parser.add_argument("--baseline-exe", type=Path)
    args = parser.parse_args()
    args.exe = args.exe.resolve()
    if args.baseline_exe:
        args.baseline_exe = args.baseline_exe.resolve()
    run(**vars(args))
