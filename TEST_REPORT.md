# Test report

## Local Release verification

Windows 11 x64, MSVC 19.29.30158, OpenCV C++ 4.10.0 and Python 3.12.4. See [README](README.md) for the exact configuration and environment setup.

| Command | Result |
|---|---|
| `cmake --build build --config Release` | Built library, CLI and CTest executable |
| `ctest --test-dir build -C Release --output-on-failure` | 1/1 CTest target passed |
| `python tools/test_pipeline.py build/Release/stabilize_video.exe` | 2/2 Python tests passed |
| `python tools/run_experiments.py build/Release/stabilize_video.exe artifacts/final-smoke --quick` | All four configurations ran and emitted demo and summary |
| README 48-frame quick start | Produced video, CSV and flow visualization with zero fallbacks |
| Full experiment, figures, quality and real-video commands | Produced measured JSON, 15 figures and three 150-frame demos |

CTest covers known rotation, scale and translation points, composed transforms, inversion, correction direction, branch unwrapping, translation consensus, similarity with an injected outlier, repeated-point rejection, truncated windows, Gaussian weights, one known Kalman update, prefix invariance, nearest and bilinear warps, support masks, analytic crop and recovery after a blank image. The Python tests check a known spectrum, frame dimensions and exact output count, estimator and jitter error bounds, the reported centered-window look-ahead, sequence-wide crop look-ahead, and empty, corrupt and aliased inputs.

The full experiment and benchmark used the revision recorded in the [manifest](benchmarks/results/manifest.json). Subsequent revisions added path validation, separate safe-crop look-ahead telemetry and formatting. The underlying motion, crop and smoothing math stayed the same.

The GitHub Actions workflow is configured for Linux. No hosted run was triggered. The equivalent build, unit/integration tests and synthetic smoke sequence ran locally on Windows.
