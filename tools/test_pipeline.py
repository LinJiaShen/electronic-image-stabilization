"""Test the normal CLI against a short independently generated sequence."""

import argparse
import subprocess
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from evaluate_stabilization import evaluate, spectrum
from generate_synthetic_video import generate


class PipelineTest(unittest.TestCase):
    def test_spectrum(self):
        time = np.arange(120) / 30
        frequency, power = spectrum(np.sin(2 * np.pi * 5 * time), 30)
        self.assertAlmostEqual(frequency[np.argmax(power)], 5)
        self.assertAlmostEqual(power.sum(), .5)

    def test_video(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            generate(directory, case="translation", width=320, height=240, frames=48)
            commands = [str(EXE), "--input", str(directory / "input.avi"),
                        "--output", str(directory / "output.avi"),
                        "--metrics", str(directory / "metrics.csv"), "--method", "gaussian"]
            subprocess.run(commands, check=True, capture_output=True)
            summary, _ = evaluate(directory / "truth.json", directory / "metrics.csv")
            self.assertEqual(summary["failures"], 0)
            self.assertLess(summary["transfer_px"], 1.0)
            self.assertLess(summary["translation_jitter_px"], .9)
            self.assertAlmostEqual(summary["lookahead_ms"], 1000 / 3)
            capture = cv2.VideoCapture(str(directory / "output.avi"))
            frames = 0
            try:
                while True:
                    ok, frame = capture.read()
                    if not ok:
                        break
                    self.assertEqual(frame.shape, (240, 320, 3))
                    frames += 1
            finally:
                capture.release()
            self.assertEqual(frames, 48)
            for content in (b"", b"not a video"):
                broken = directory / "broken.avi"
                broken.write_bytes(content)
                commands[2] = str(broken)
                self.assertNotEqual(subprocess.run(commands, capture_output=True).returncode, 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    EXE = parser.parse_args().exe.resolve()
    unittest.main(argv=[__file__])

