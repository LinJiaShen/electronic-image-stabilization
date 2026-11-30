"""Evaluate public clips with independent ORB apparent-motion proxies."""

import argparse
import csv
import hashlib
import json
import subprocess
import urllib.request
from pathlib import Path

import cv2
import numpy as np

from generate_synthetic_video import writer

SOURCES = {
    "pedestrians": (
        "https://upload.wikimedia.org/wikipedia/commons/a/ae/Video_Codec_Test_pedestrian_area_1080p25.y4m.webm",
        "51e89a672896e45cca17aa46cd223630a6266e26", "Taurus Media Technik, CC0 1.0", 25),
    "riding": (
        "https://upload.wikimedia.org/wikipedia/commons/c/ca/Riding_a_street_in_Shanghai_01.webm",
        "9011bc70a65929e6fb6f99a66074d435c3915c0b", "Rose Abrams, CC BY 4.0", 26733 / 892),
}


def fixture(directory, source):
    url, sha1, _, fps = SOURCES[source]
    media = directory / "source.webm"
    if not media.exists():
        request = urllib.request.Request(url, headers={"User-Agent": "EISLab/1.0 research reproduction"})
        with urllib.request.urlopen(request, timeout=30) as response:
            media.write_bytes(response.read())
    if hashlib.sha1(media.read_bytes()).hexdigest() != sha1:
        raise ValueError(f"Source checksum mismatch for {source}")
    capture = cv2.VideoCapture(str(media))
    if not capture.isOpened():
        raise OSError("Cannot decode source")
    width, height = int(capture.get(3)), int(capture.get(4))
    size = (640, 2 * round(320 * height / width))
    target = writer(directory / "input.avi", fps, size)
    count = 0
    try:
        for _ in range(150):
            ok, image = capture.read()
            if not ok:
                break
            target.write(cv2.resize(image, size, interpolation=cv2.INTER_AREA))
            count += 1
    finally:
        target.release()
        capture.release()
    if count != 150:
        raise ValueError(f"Expected 150 decoded frames, got {count}")
    return fps, size


def compare(directory, fps, size, attribution):
    left = cv2.VideoCapture(str(directory / "input.avi"))
    right = cv2.VideoCapture(str(directory / "gaussian.avi"))
    orb = cv2.ORB_create(900)
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    target = writer(directory / "demo_real.avi", fps, (2 * size[0], size[1] + 48))
    previous = [None, None]
    measurements = [[], []]
    center = np.array([(size[0] - 1) / 2, (size[1] - 1) / 2, 1])
    with (directory / "frames.csv").open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    try:
        for row in rows:
            panels = []
            for i, capture in enumerate((left, right)):
                ok, image = capture.read()
                if not ok:
                    raise ValueError("Decode ended before telemetry")
                # Use the central field in both streams to limit border features.
                mask = np.zeros(image.shape[:2], dtype=np.uint8)
                h, w = mask.shape
                mask[h // 8:7 * h // 8, w // 8:7 * w // 8] = 255
                keypoints, descriptors = orb.detectAndCompute(image, mask)
                if previous[i] is not None:
                    old, old_desc = previous[i]
                    matches = [] if descriptors is None or old_desc is None else [
                        m for m in matcher.match(old_desc, descriptors) if m.distance < 48]
                    displacement = None
                    angle = None
                    if len(matches) >= 12:
                        a = np.float32([old[m.queryIdx].pt for m in matches])
                        b = np.float32([keypoints[m.trainIdx].pt for m in matches])
                        fit, inliers = cv2.estimateAffinePartial2D(a, b, ransacReprojThreshold=2)
                        if fit is not None and np.count_nonzero(inliers) >= max(12, len(matches) * .35):
                            displacement = float(np.linalg.norm(fit @ center - center[:2]))
                            angle = float(np.rad2deg(np.arctan2(fit[1, 0], fit[0, 0])))
                    measurements[i].append((displacement, angle))
                previous[i] = keypoints, descriptors
                panel = cv2.copyMakeBorder(image, 25, 23, 0, 0, cv2.BORDER_CONSTANT)
                runtime = sum(float(row[k]) for k in ("detect_ms", "track_ms", "estimate_ms",
                                                     "compose_ms", "smooth_ms", "border_ms", "warp_ms"))
                label = f"Original | {row['frame']}" if i == 0 else (
                    f"Gaussian | {row['frame']} | {row['status']} | {row['inliers']} inliers | {runtime:.1f} ms")
                for text, height in ((label, 17), (attribution, h + 42)):
                    cv2.putText(panel, text, (10, height), cv2.FONT_HERSHEY_SIMPLEX,
                                .45, (240, 240, 240), 1, cv2.LINE_AA)
                panels.append(panel)
            target.write(np.hstack(panels))
    finally:
        target.release()
        left.release()
        right.release()
    paired = [i for i, (a, b) in enumerate(zip(*measurements))
              if a[0] is not None and b[0] is not None]
    return dict(frames=len(rows), fps=fps, size=size, paired_steps=len(paired),
                fallback=sum(r["status"] != "ok" for r in rows[1:]),
                retained_area=float(rows[0]["retained_area"]),
                mean_invalid_area=float(np.mean([float(r["invalid_area"]) for r in rows])),
                proxy=[dict(valid=sum(v[0] is not None for v in values),
                            center_step_rms_px=float(np.sqrt(np.mean(
                                [values[i][0] ** 2 for i in paired]))) if paired else None,
                            angle_step_rms_deg=float(np.sqrt(np.mean(
                                [values[i][1] ** 2 for i in paired]))) if paired else None)
                       for values in measurements])


def main(exe, root):
    cv2.setNumThreads(1)
    cv2.setRNGSeed(42)
    results = {}
    for name, (url, sha1, credit, _) in SOURCES.items():
        directory = root / name
        directory.mkdir(parents=True, exist_ok=True)
        fps, size = fixture(directory, name)
        command = [str(exe), "--input", str(directory / "input.avi"), "--output",
                   str(directory / "gaussian.avi"), "--metrics", str(directory / "frames.csv"),
                   "--method", "gaussian", "--zoom", "1.12"]
        subprocess.run(command, check=True)
        results[name] = dict(url=url, sha1=sha1, attribution=credit,
                             command=["<stabilize_video>", *command[1:]],
                             **compare(directory, fps, size, credit))
    (root / "summary.json").write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    main(args.exe.resolve(), args.directory)
