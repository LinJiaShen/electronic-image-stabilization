"""Independent ORB real-video proxy in source pixel units."""

import csv
from pathlib import Path

import cv2
import numpy as np

from evaluate_stabilization import matrices
from generate_synthetic_video import writer


def rows(path):
    with Path(path).open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def proxy(video, csv_path, case):
    capture = cv2.VideoCapture(str(video))
    orb = cv2.ORB_create(1400)
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    telemetry = rows(csv_path)
    def coefficient(key):
        return np.array([float(row["correction_" + key]) for row in telemetry])

    corrections = matrices(*(coefficient(key) for key in ("x", "y", "theta", "log_scale")))
    estimate = np.full((len(telemetry) - 1, 3), np.nan)
    features = []
    coverage = []
    previous = None
    try:
        for i, row in enumerate(telemetry):
            valid, image = capture.read()
            if not valid:
                raise ValueError("Video and diagnostic frame counts differ")
            h, w = image.shape[:2]
            center = np.array([(w - 1) / 2, (h - 1) / 2])
            mask = np.zeros((h, w), np.uint8)
            if case == "pedestrians":
                # The upper band and top corners favor distant stationary structure.
                mask[h // 16:3 * h // 8, w // 16:15 * w // 16] = 255
            elif case == "riding":
                mask[h // 9:5 * h // 8, w // 12:11 * w // 12] = 255
            else:
                mask[h // 10:h // 2, w // 12:11 * w // 12] = 255
            zoom = float(row["zoom"])
            z = np.eye(3)
            z[:2, :2] *= zoom
            z[:2, 2] = (1 - zoom) * center
            mask = cv2.warpAffine(mask, (z @ corrections[i])[:2], (w, h), flags=cv2.INTER_NEAREST)
            mask = cv2.erode(mask, np.ones((13, 13), np.uint8))
            points, current = orb.detectAndCompute(image, mask)
            features.append(len(points))
            if previous is not None and current is not None and previous[1] is not None:
                old, descriptors = previous
                matches = [m for m in matcher.match(descriptors, current) if m.distance < 48]
                if len(matches) >= 12:
                    a = np.float32([old[m.queryIdx].pt for m in matches])
                    b = np.float32([points[m.trainIdx].pt for m in matches])
                    fit, inliers = cv2.estimateAffinePartial2D(a, b, ransacReprojThreshold=2)
                    if fit is not None:
                        keep = inliers.ravel().astype(bool)
                        hull = cv2.contourArea(cv2.convexHull(a[keep])) / (w * h)
                        if keep.sum() >= max(12, .35 * len(matches)) and hull >= .015:
                            estimate[i - 1, :2] = (fit[:, :2] @ center + fit[:, 2] - center) / zoom
                            estimate[i - 1, 2] = np.rad2deg(np.arctan2(fit[1, 0], fit[0, 0]))
                            coverage.append(hull)
            previous = points, current
    finally:
        capture.release()
    return estimate, dict(mean_features=float(np.mean(features)),
                          valid=int(np.isfinite(estimate[:, 0]).sum()),
                          mean_hull=float(np.mean(coverage)) if coverage else 0)


def summary(proxies):
    common = np.logical_and.reduce([np.isfinite(item[0][:, 0]) for item in proxies.values()])
    result = {}
    for name, (values, metadata) in proxies.items():
        consecutive = common[1:] & common[:-1]
        result[name] = dict(**metadata, common=int(common.sum()), steps=len(values),
                            center_rms=float(np.sqrt(np.mean(np.sum(values[common, :2] ** 2, axis=1))))
                            if common.any() else None,
                            angle_rms=float(np.sqrt(np.mean(values[common, 2] ** 2)))
                            if common.any() else None,
                            center_acceleration=float(np.sqrt(np.mean(np.sum(
                                np.diff(values[:, :2], axis=0)[consecutive] ** 2, axis=1))))
                            if consecutive.any() else None)
    return result


def demo(folder, names):
    caps = [cv2.VideoCapture(str(folder / f"{name}.avi")) for name in names]
    handle = writer(folder / "comparison.avi", caps[0].get(cv2.CAP_PROP_FPS),
                    (384 * len(names), 244))
    try:
        while True:
            frames = [cap.read() for cap in caps]
            if not frames[0][0]:
                break
            if not all(ok for ok, _ in frames):
                raise ValueError("Demo stream ended early")
            panels = []
            for name, (_, frame) in zip(names, frames):
                scale = min(384 / frame.shape[1], 214 / frame.shape[0])
                size = tuple(round(value * scale) for value in frame.shape[1::-1])
                resized = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
                panel = np.zeros((244, 384, 3), np.uint8)
                x, y = (384 - size[0]) // 2, 30 + (214 - size[1]) // 2
                panel[y:y + size[1], x:x + size[0]] = resized
                cv2.putText(panel, {"original": "Original at matched zoom", "B0": "Phase I",
                                    "B5": "Phase II edge + confidence"}[name], (10, 22),
                            cv2.FONT_HERSHEY_SIMPLEX, .57, (255, 255, 255), 1, cv2.LINE_AA)
                panels.append(panel)
            handle.write(np.hstack(panels))
    finally:
        handle.release()
        for cap in caps:
            cap.release()
