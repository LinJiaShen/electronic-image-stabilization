"""Create time-sampled full-interval GitHub GIFs from saved publication inputs."""

import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw


def preview(sources, labels, output, zoom_first=False):
    streams = [cv2.VideoCapture(str(path)) for path in sources]
    fps = streams[0].get(cv2.CAP_PROP_FPS)
    frames = []
    frame_index = 0
    next_sample = 0.
    try:
        if fps <= 0 or not all(stream.isOpened() for stream in streams):
            raise ValueError(f"Could not read inputs for {output}")
        while True:
            decoded = [stream.read() for stream in streams]
            ready = [ok for ok, _ in decoded]
            if not any(ready):
                break
            if not all(ready):
                raise ValueError(f"Panel length mismatch for {output}")
            timestamp = frame_index / fps
            frame_index += 1
            if timestamp + .5 / fps < next_sample:
                continue
            next_sample += 1 / 6
            canvas = Image.new("RGB", (600, 162), "#17212b")
            draw = ImageDraw.Draw(canvas)
            for index, (label, (_, frame)) in enumerate(zip(labels, decoded)):
                height, width = frame.shape[:2]
                if zoom_first and index != 1:
                    matrix = cv2.getRotationMatrix2D(((width - 1) / 2, (height - 1) / 2),
                                                     0, 1.12)
                    frame = cv2.warpAffine(frame, matrix, (width, height))
                factor = min(200 / width, 132 / height)
                size = tuple(round(value * factor) for value in (width, height))
                panel = Image.fromarray(cv2.cvtColor(
                    cv2.resize(frame, size, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB))
                canvas.paste(panel, (200 * index + (200 - size[0]) // 2,
                                     30 + (132 - size[1]) // 2))
                draw.text((200 * index + 6, 8), label, fill="white")
            draw.text((545, 8), f"{timestamp:04.1f}s", fill="white")
            frames.append(canvas.quantize(colors=96, dither=Image.Dither.NONE))
    finally:
        for stream in streams:
            stream.release()
    if not frames:
        raise ValueError(f"No frames for {output}")
    frames[0].save(output, save_all=True, append_images=frames[1:], duration=170,
                   loop=0, optimize=True)


def main(artifacts, destination):
    destination.mkdir(parents=True, exist_ok=True)
    combined = artifacts / "experiments/combined"
    preview([combined / f"{name}.avi" for name in ("input", "gaussian", "reference")],
            ("Shaken input", "Phase I Gaussian", "Intended reference"),
            destination / "synthetic.gif", zoom_first=True)
    for name, split in (("foreground", "heldout"), ("handheld", "heldout"),
                        ("riding", "development")):
        folder = artifacts / "phase2" / split / name
        preview([folder / f"{variant}.avi" for variant in ("original", "B0", "B5")],
                ("Original at equal crop", "Phase I Gaussian", "Phase II edge + confidence"),
                destination / f"{name}.gif")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    main(args.artifacts, args.destination)
