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
from phase2_fixtures import generate as generate_layered
from phase2_proxy import rows


class PipelineTest(unittest.TestCase):
    def test_spectrum(self):
        time = np.arange(120) / 30
        frequency, power = spectrum(np.sin(2 * np.pi * 5 * time), 30)
        self.assertAlmostEqual(frequency[np.argmax(power)], 5)
        self.assertAlmostEqual(power.sum(), .5)

    def test_failed_motion_disables_confidence_correction(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            generate_layered(directory, "abrupt", seed=101, frames=49)
            telemetry = directory / "frames.csv"
            subprocess.run([str(EXE), "--input", str(directory / "input.avi"), "--metrics",
                            str(telemetry), "--benchmark", "yes", "--confidence", "yes"],
                           check=True, capture_output=True)
            data = rows(telemetry)
            failure = next(i for i, row in enumerate(data) if row["fallback_reason"])
            row = data[failure]
            self.assertEqual(row["reinitialized"], "1")
            self.assertEqual(row["correction_gain"], "0")
            self.assertEqual(float(row["correction_center_px"]), 0)
            if data[failure + 1]["status"] == "ok":
                self.assertLessEqual(float(data[failure + 1]["correction_gain"]), .2)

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
            safe = commands + ["--zoom", "safe"]
            safe[6] = str(directory / "safe.csv")
            subprocess.run(safe, check=True, capture_output=True)
            safe_summary, _ = evaluate(directory / "truth.json", directory / "safe.csv")
            self.assertEqual(safe_summary["border_frames"], 0)
            self.assertAlmostEqual(safe_summary["crop_lookahead_ms"], 4700 / 3)
            phase2 = commands.copy()
            phase2[6] = str(directory / "phase2.csv")
            phase2[8] = "fixed_lag"
            subprocess.run(phase2 + ["--lag", "3", "--geometry", "edge",
                                     "--confidence", "yes"], check=True, capture_output=True)
            phase2_summary, diagnostics = evaluate(directory / "truth.json", directory / "phase2.csv")
            self.assertAlmostEqual(phase2_summary["lookahead_ms"], 100)
            self.assertLess(phase2_summary["transfer_px"], 1)
            self.assertIn("fallback_reason", diagnostics["rows"][0])
            original = (directory / "input.avi").read_bytes()
            aliased = commands.copy()
            aliased[4] = str(directory / "missing" / ".." / "input.avi")
            self.assertNotEqual(subprocess.run(aliased, capture_output=True).returncode, 0)
            self.assertEqual((directory / "input.avi").read_bytes(), original)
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
