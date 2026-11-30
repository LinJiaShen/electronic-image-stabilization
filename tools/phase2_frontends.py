"""Isolate LK tuning and ORB recovery on development correspondences only."""

import argparse
import json
import time
from pathlib import Path

import cv2
import numpy as np

from phase2_models import fit, project

VARIANTS = {
    "lk_pairwise": {},
    "no_grid": {"grid": 1},
    "lower_quality": {"quality": .003},
    "higher_quality": {"quality": .03},
    "larger_window": {"window": 31},
    "deeper_pyramid": {"depth": 4},
    "adaptive_window": {"adaptive": True},
    "orb": {"orb": True},
    "orb_recovery": {"recovery": True},
}


def corners(image, grid, quality):
    points = []
    for iy in range(grid):
        for ix in range(grid):
            h, w = image.shape
            x, y = ix * w // grid, iy * h // grid
            tile = image[y:(iy + 1) * h // grid, x:(ix + 1) * w // grid]
            chosen = cv2.goodFeaturesToTrack(tile, int(np.ceil(360 / grid ** 2)), quality, 12)
            if chosen is not None:
                points.extend(chosen.reshape(-1, 2) + [x, y])
    return np.asarray(points, dtype=np.float32).reshape(-1, 2)


def lk(a, b, grid=4, quality=.01, window=21, depth=3):
    x = corners(a, grid, quality)
    if len(x) < 6:
        return x[:0], x[:0]
    parameters = dict(winSize=(window, window), maxLevel=depth)
    y, forward, _ = cv2.calcOpticalFlowPyrLK(a, b, x, None, **parameters)
    backward, reverse, _ = cv2.calcOpticalFlowPyrLK(b, a, y, None, **parameters)
    valid = ((forward.ravel() != 0) & (reverse.ravel() != 0) &
             (np.linalg.norm(x - backward, axis=1) <= 1.25) &
             np.all((y >= 0) & (y < np.array(b.shape[::-1])), axis=1))
    return x[valid], y[valid]


def descriptors(orb, matcher, a, b):
    points_a, fa = orb.detectAndCompute(a, None)
    points_b, fb = orb.detectAndCompute(b, None)
    pairs = [] if fa is None or fb is None else [
        m for m in matcher.match(fa, fb) if m.distance < 48]
    return (np.float32([points_a[m.queryIdx].pt for m in pairs]).reshape(-1, 2),
            np.float32([points_b[m.trainIdx].pt for m in pairs]).reshape(-1, 2))


def accepted(a, b):
    matrix = fit("similarity", a, b)
    if matrix is None:
        return None
    residual = np.linalg.norm(project(matrix, a) - b, axis=1)
    good = residual <= 2
    if (good.mean() < .45 or good.sum() < 6 or np.sqrt(np.mean(residual[good] ** 2)) > 1.6 or
            cv2.contourArea(cv2.convexHull(a[good])) < .015 * 640 * 480):
        return None
    return matrix


def compare(folder):
    truth = json.loads((folder / "truth.json").read_text(encoding="utf-8"))
    applied = np.array([entry["applied"] for entry in truth["frames"]])
    probe = np.float32([[640 * x, 480 * y] for x in (.1, .5, .9) for y in (.1, .5, .9)])
    capture = cv2.VideoCapture(str(folder / "input.avi"))
    images = []
    try:
        for _ in range(65):
            ok, frame = capture.read()
            if not ok:
                break
            images.append(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
    finally:
        capture.release()
    if len(images) < 2:
        raise ValueError(f"Fixture has no frame pairs: {folder}")
    orb = cv2.ORB_create(900)
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    output = {}
    for name, config in VARIANTS.items():
        settings = {key: value for key, value in config.items() if key in
                    ("grid", "quality", "window", "depth")}
        errors, counts, elapsed = [], [], []
        fallback = recovery = 0
        previous_shift = 0
        for i, (a, b) in enumerate(zip(images, images[1:])):
            start = time.perf_counter()
            if config.get("adaptive"):
                settings["window"] = 31 if previous_shift > 7 else 21
            x, y = descriptors(orb, matcher, a, b) if config.get("orb") else lk(a, b, **settings)
            estimate = accepted(x, y)
            if estimate is None and config.get("recovery"):
                x, y = descriptors(orb, matcher, a, b)
                estimate = accepted(x, y)
                recovery += estimate is not None
            elapsed.append(1000 * (time.perf_counter() - start))
            if estimate is None:
                fallback += 1
                estimate = np.eye(3)
            previous_shift = np.linalg.norm(project(estimate, probe[4:5])[0] - probe[4])
            exact = applied[i + 1] @ np.linalg.inv(applied[i])
            errors.extend(np.linalg.norm(project(estimate, probe) - project(exact, probe), axis=1))
            counts.append(len(x))
        output[name] = dict(steps=len(counts), fallbacks=fallback, recovered=recovery,
                            transfer_rms=float(np.sqrt(np.mean(np.square(errors)))),
                            candidates=float(np.mean(counts)), mean_ms=float(np.mean(elapsed)))
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("development", type=Path)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    cv2.setRNGSeed(42)
    data = {case: compare(args.development / case) for case in ("foreground", "abrupt", "clipping")}
    (args.development / "frontends.json").write_text(json.dumps(data, indent=2),
                                                      encoding="utf-8", newline="\n")
