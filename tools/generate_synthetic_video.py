"""Generate independent planar-scene fixtures and exact per-frame transforms."""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

CASES = ("translation", "rotation", "pan", "zoom", "combined", "impulse",
         "flat", "occlusion", "blur", "exposure", "noise")


def writer(path, fps, size):
    handle = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, size)
    if not handle.isOpened():
        raise OSError(f"Cannot write {path}")
    return handle


def scene(rng, width, height, flat):
    image = np.full((height, width, 3), (87, 100, 110), np.uint8)
    if flat:
        return image
    for _ in range(1500):
        x, y = rng.integers([0, 0], [width, height]).tolist()
        color = tuple(rng.integers(25, 238, 3).tolist())
        radius = int(rng.integers(3, max(5, width // 40)))
        if x % 2:
            cv2.circle(image, (x, y), radius, color, -1, cv2.LINE_AA)
        else:
            cv2.rectangle(image, (x, y), (x + 2 * radius, y + radius), color, -1)
    for y in range(45, height, 110):
        for x in range(30, width, 150):
            cv2.putText(image, f"{x // 10}.{y // 10}", (x, y), cv2.FONT_HERSHEY_SIMPLEX,
                        .52, (245, 230, 215), 1, cv2.LINE_AA)
    return image


def generate(directory, case="combined", width=640, height=480, frames=120,
             fps=30, seed=71, strength=1.0, reference=False, severity=1.0):
    directory.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    margin = max(width, height) // 5
    world = scene(rng, width + 2 * margin, height + 2 * margin, case == "flat")
    center = ((width - 1) / 2, (height - 1) / 2)
    source_offset = np.array([[1, 0, -margin], [0, 1, -margin], [0, 0, 1]])
    truth = []
    raw = writer(directory / "input.avi", fps, (width, height))
    clean = writer(directory / "reference.avi", fps, (width, height)) if reference else None

    def transform(x, y, degrees, scale):
        affine = cv2.getRotationMatrix2D(center, -degrees, scale)
        affine[:, 2] += [x, y]
        return np.vstack((affine, [0, 0, 1]))

    try:
        for index in range(frames):
            t = index / fps
            pan = case not in ("translation", "rotation", "flat")
            x = width * .04 * np.sin(2 * np.pi * .36 * t) if pan else 0
            y = height * .018 * np.sin(2 * np.pi * .52 * t) if pan else 0
            angle = .65 * np.sin(2 * np.pi * .45 * t) if case == "combined" else 0
            scale = 1 + .035 * np.sin(2 * np.pi * .31 * t) if case in ("zoom", "combined") else 1
            intended = transform(x, y, angle, scale)
            dx = strength * width / 640 * 8 * np.sin(2 * np.pi * 5.2 * t)
            dy = strength * height / 480 * 6 * np.sin(2 * np.pi * 7 * t)
            da = strength * .9 * np.sin(2 * np.pi * 6 * t)
            if case == "rotation":
                dx = dy = 0
            if case in ("translation", "pan"):
                da = 0
            if case == "impulse" and frames // 2 <= index < frames // 2 + 3:
                dx += width * .16
                da += 12
            jitter = transform(dx, dy, da, 1)
            applied = jitter @ intended
            image = cv2.warpAffine(world, (applied @ source_offset)[:2], (width, height))
            if case == "occlusion":
                left = int(width * (.15 + .25 * (1 + np.sin(5 * t))))
                region = image[height // 5:4 * height // 5, left:left + width // 4]
                region[:] = (30, 75, 150)
                for line in range(0, region.shape[0], 19):
                    region[line:line + 3] = (220, 190, 50)
            if case == "blur" and index % 18 >= 7:
                kernel = np.full((1, 1 + 2 * int(10 * severity)), 1., np.float32)
                image = cv2.filter2D(image, -1, kernel / kernel.sum())
            if case == "exposure":
                image = np.clip(image * (1 + .55 * severity * np.sin(23 * t)), 0, 255).astype(np.uint8)
            if case == "noise":
                image = np.clip(image + rng.normal(0, 12 * severity, image.shape), 0, 255).astype(np.uint8)
            raw.write(image)
            if clean is not None:
                clean.write(cv2.warpAffine(world, (intended @ source_offset)[:2], (width, height)))
            truth.append({"timestamp": t, "intended": intended.tolist(), "jitter": jitter.tolist(),
                          "applied": applied.tolist()})
    finally:
        raw.release()
        if clean is not None:
            clean.release()
    metadata = dict(case=case, width=width, height=height, fps=fps, seed=seed,
                    strength=strength, severity=severity, frames=truth)
    (directory / "truth.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--case", choices=CASES, default="combined")
    for name, default in (("width", 640), ("height", 480), ("frames", 120),
                          ("fps", 30), ("seed", 71)):
        parser.add_argument(f"--{name}", type=int, default=default)
    parser.add_argument("--strength", type=float, default=1.0)
    parser.add_argument("--severity", type=float, default=1.0)
    parser.add_argument("--reference", action="store_true")
    args = parser.parse_args()
    generate(**vars(args))

