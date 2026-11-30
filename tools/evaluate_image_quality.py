"""Compare encoded interpolators with a matched-field intended reference."""

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np

from evaluate_stabilization import matrices


def score(directory):
    names = ("gaussian", "nearest")
    with (directory / "gaussian.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    streams = [cv2.VideoCapture(str(directory / f"{name}.avi"))
               for name in ("reference", *names)]
    scores = {name: [] for name in names}

    def blur(image):
        return cv2.GaussianBlur(image, (11, 11), 1.5)

    try:
        for row in rows:
            frames = [stream.read() for stream in streams]
            if not all(valid for valid, _ in frames):
                raise ValueError("Encoded stream ended early")
            reference, *outputs = [image for _, image in frames]
            height, width = reference.shape[:2]
            zoom = float(row["zoom"])
            center = np.array([(width - 1) / 2, (height - 1) / 2])
            zoom_affine = np.column_stack((zoom * np.eye(2), (1 - zoom) * center))
            target = cv2.warpAffine(reference, zoom_affine, (width, height))
            correction = matrices(*(np.array([float(row[f"correction_{key}"])])
                                    for key in ("x", "y", "theta", "log_scale")))[0]
            affine = zoom_affine @ correction
            full = np.ones((height, width), np.float32)
            mask = cv2.warpAffine(full, affine, (width, height)) == 1
            mask &= cv2.warpAffine(full, affine, (width, height), flags=cv2.INTER_NEAREST) == 1
            mask = cv2.erode(mask.astype(np.uint8), np.ones((11, 11), np.uint8)).astype(bool)
            for name, output in zip(names, outputs):
                x = cv2.cvtColor(target, cv2.COLOR_BGR2GRAY).astype(np.float64)
                y = cv2.cvtColor(output, cv2.COLOR_BGR2GRAY).astype(np.float64)
                mse = np.mean((x[mask] - y[mask]) ** 2)
                mx, my = blur(x), blur(y)
                vx, vy = blur(x * x) - mx ** 2, blur(y * y) - my ** 2
                cov = blur(x * y) - mx * my
                c1, c2 = (255 * .01) ** 2, (255 * .03) ** 2
                ssim = ((2 * mx * my + c1) * (2 * cov + c2) /
                        ((mx ** 2 + my ** 2 + c1) * (vx + vy + c2)))
                scores[name].append([10 * np.log10(255 ** 2 / mse), ssim[mask].mean()])
    finally:
        for stream in streams:
            stream.release()
    return {name: dict(zip(("mean_psnr_db", "mean_ssim"), np.mean(values, axis=0)))
            for name, values in scores.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("combined", type=Path)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    print(json.dumps(score(args.combined), indent=2))
