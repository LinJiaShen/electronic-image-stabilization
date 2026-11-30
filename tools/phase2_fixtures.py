"""Deterministic layered Phase II fixtures and one checksum-pinned handheld excerpt."""

import hashlib
import json
import urllib.request

import cv2
import numpy as np

from generate_synthetic_video import scene, writer

CASES = ("foreground", "multi_object", "low_texture", "parallax", "abrupt",
         "mixed", "clipping", "blur", "occlusion", "cut")
HANDHELD_URL = "https://upload.wikimedia.org/wikipedia/commons/d/d7/Video_image_stabilization.ogv"
HANDHELD_SHA1 = "b953b134938a1872adeed8f7ac3cefa9c0ad1335"


def generate(folder, case, seed, frames=100):
    folder.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    w, h, fps = 640, 480, 30
    pad = 98
    bg = scene(rng, w + 2 * pad, h + 2 * pad, False)
    if case == "low_texture":
        bg = cv2.addWeighted(cv2.GaussianBlur(bg, (51, 51), 18), .05,
                             np.full_like(bg, 100), .95, 0)
    after_cut = scene(rng, w + 2 * pad, h + 2 * pad, False)
    near = scene(rng, 640, 480, False)
    shift = np.array([[1, 0, -pad], [0, 1, -pad], [0, 0, 1.]])
    truth = []
    handle = writer(folder / "input.avi", fps, (w, h))
    offset = rng.uniform(-.4, .4)

    def matrix(x, y, angle):
        fit = cv2.getRotationMatrix2D(((w - 1) / 2, (h - 1) / 2), -angle, 1.)
        fit[:, 2] += [x, y]
        return np.vstack((fit, [0., 0., 1.]))

    def layer(image, x, y, width, height, tile):
        x, y = int(x), int(y)
        a, b, c, d = max(0, x), max(0, y), min(w, x + width), min(h, y + height)
        image[b:d, a:c] = tile[b - y:d - y, a - x:c - x]

    try:
        for index in range(frames):
            t = index / fps
            static = case in ("foreground", "low_texture", "multi_object")
            target = np.eye(3) if static else matrix(26 * np.sin(2.4 * t), 9 * np.sin(3 * t),
                                                     .4 * np.sin(2 * t))
            shake = np.eye(3) if static else matrix(7 * np.sin((31 + offset) * t),
                                                   5 * np.sin((42 - offset) * t),
                                                   .7 * np.sin((36 + offset) * t))
            if case == "abrupt" and 42 <= index < 45:
                shake = matrix(92, 28, 8) @ shake
            applied = shake @ target
            canvas = after_cut if case == "cut" and index >= 50 else bg
            image = cv2.warpAffine(canvas, (applied @ shift)[:2], (w, h))
            if case in ("foreground", "multi_object", "low_texture", "occlusion"):
                x = 103 + 55 * np.sin((5.2 + offset) * t)
                y = 65 + 28 * np.sin((7.4 - offset) * t)
                layer(image, x, y, 405, 336, near)
                if case == "multi_object":
                    layer(image, 455 + 42 * np.cos(9 * t), 231 + 54 * np.sin(7 * t),
                          163, 166, near[150:, 280:])
            if case == "parallax":
                foreground = matrix(65 * np.sin(2.4 * t) + 16 * np.sin(31 * t),
                                    22 * np.sin(3 * t) + 12 * np.sin(42 * t), 0)
                layer(image, 109 + foreground[0, 2], 83 + foreground[1, 2], 406, 321, near)
            if case == "blur" and index % 19 > 7:
                image = cv2.blur(image, (33, 1))
            if case == "clipping":
                image = np.clip(image * (1 + .86 * np.sin(22 * t)), 0, 255).astype(np.uint8)
            handle.write(image)
            truth.append(dict(applied=applied.tolist(), intended=target.tolist(),
                              cut=case == "cut" and index == 50))
    finally:
        handle.release()
    info = dict(seed=seed, case=case, width=w, height=h, fps=fps, frames=truth)
    (folder / "truth.json").write_text(json.dumps(info), encoding="utf-8")


def handheld(folder):
    folder.mkdir(parents=True, exist_ok=True)
    source = folder / "source.ogv"
    if not source.exists():
        request = urllib.request.Request(HANDHELD_URL, headers={"User-Agent": "EISLab/2.0"})
        with urllib.request.urlopen(request, timeout=30) as response:
            source.write_bytes(response.read())
    if hashlib.sha1(source.read_bytes()).hexdigest() != HANDHELD_SHA1:
        raise ValueError("Handheld source checksum mismatch")
    capture = cv2.VideoCapture(str(source))
    # Keep only the left Original panel, excluding its label and comparison panel.
    handle = writer(folder / "input.avi", 30, (480, 336))
    count = 0
    try:
        for _ in range(150):
            ok, frame = capture.read()
            if not ok:
                raise ValueError(f"Handheld source ended at frame {count}")
            handle.write(frame[20:356, :480])
            count += 1
    finally:
        handle.release()
        capture.release()
