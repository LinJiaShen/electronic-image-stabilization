"""Compare model extrapolation on spatially held-out observations and known truth."""

import csv
import json

import cv2
import numpy as np


def project(matrix, points):
    homogeneous = np.column_stack((points, np.ones(len(points)))) @ matrix.T
    with np.errstate(divide="ignore", invalid="ignore"):
        return homogeneous[:, :2] / homogeneous[:, 2:]


def fit(name, a, b):
    minimum = {"translation": 1, "similarity": 2, "affine": 3, "homography": 4}[name]
    if len(a) < max(minimum, 6):
        return None
    if name == "translation":
        offsets = b - a
        good = np.linalg.norm(offsets[:, None] - offsets[None, :], axis=2) <= 2
        mask = good[np.argmax(good.sum(axis=1))]
        matrix = np.column_stack((np.eye(2), offsets[mask].mean(axis=0)))
    elif name == "similarity":
        matrix, mask = cv2.estimateAffinePartial2D(a, b, ransacReprojThreshold=2)
    elif name == "affine":
        matrix, mask = cv2.estimateAffine2D(a, b, ransacReprojThreshold=2)
    else:
        matrix, mask = cv2.findHomography(a, b, cv2.RANSAC, 2)
    if matrix is None or not np.isfinite(matrix).all() or np.count_nonzero(mask) < 6:
        return None
    if name != "homography":
        matrix = np.vstack((matrix, [0, 0, 1]))
    return matrix


def compare(folder):
    truth = json.loads((folder / "truth.json").read_text(encoding="utf-8"))
    w, h = truth["width"], truth["height"]
    applied = np.array([frame["applied"] for frame in truth["frames"]])
    exact = applied[1:] @ np.linalg.inv(applied[:-1])
    grid = np.float32([[x * w, y * h] for x in (.1, .5, .9) for y in (.1, .5, .9)])
    samples = {}
    with (folder / "matches.csv").open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            samples.setdefault(int(row["frame"]), []).append(
                [float(row[key]) for key in ("x", "y", "u", "v")])
    result = {}
    for name, dof in (("translation", 2), ("similarity", 4), ("affine", 6), ("homography", 8)):
        error, observed = [], []
        failures = 0
        for index, target in enumerate(exact, 1):
            sample = np.asarray(samples.get(index, []), dtype=np.float32).reshape(-1, 4)
            a, b = sample[:, :2], sample[:, 2:]
            tiles = (a / [w / 8, h / 8]).astype(int)
            train = (tiles.sum(axis=1) + index) % 4 != 0
            matrix = fit(name, a[train], b[train])
            predicted = project(matrix, grid) if matrix is not None else grid
            if matrix is None or not np.isfinite(predicted).all():
                failures += 1
                matrix = np.eye(3)
                predicted = grid
            error.extend(np.linalg.norm(predicted - project(target, grid), axis=1))
            test = np.linalg.norm(project(matrix, a[~train]) - b[~train], axis=1)
            observed.extend(np.minimum(np.nan_to_num(test, nan=50, posinf=50), 50))
        normalize = np.hypot(w, h)
        result[name] = dict(dof=dof, failures=failures,
                            truth_rms=float(np.sqrt(np.mean(np.square(error)))),
                            normalized_holdout_rms=float(np.sqrt(np.mean(np.square(observed))) /
                                                         normalize) if observed else None,
                            holdout_count=len(observed))
    return result
