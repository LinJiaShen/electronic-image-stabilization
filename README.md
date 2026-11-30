# Electronic Image Stabilization Lab

A C++17 and OpenCV research prototype for stabilizing video from image measurements alone. It demonstrates feature tracking, robust geometry, temporal filtering, compensation and reproducible evaluation.

![Shaken input, Gaussian stabilization and intended reference](examples/preview.jpg)


## Robustness robustness research

The robustness branch adds optional edge-supported fitting, confidence-controlled correction, and causal or bounded-look-ahead smoothing. Default flags preserve baseline behavior. On a held-out textured static-camera scene, edge finding reduced background transfer error from 8.30 to 0.19 px RMS. The riding development excerpt still had many rejected estimates and the common-subset proxy worsened despite fewer fallbacks. On a held-out handheld excerpt, both Gaussian variants improved the apparent-motion proxy relative to the input, with the Baseline configuration scoring better than the combined Robustness variant.

See the [Robustness delivery report](ROBUSTNESS_REPRODUCTION.md), [measured benchmarks](ROBUSTNESS_BENCHMARK.md), [frozen protocol](docs/research/experiment_protocol.md), and [figure inventory](examples/phase2/README.md). Baseline numerical results and plots below remain historical baseline records.

## Pipeline

![Stabilization and evaluation pipeline](examples/figures/01_architecture.png)

At each step, grid-balanced Shi–Tomasi corners are tracked with pyramidal Lucas–Kanade in both directions. A robust fit estimates translation or similarity. Similarity adds rotation and uniform scale. Validation gates check support, residual and plausible motion. Failed fits use an identity increment, reset features and emit a reason in the CSV.

Pixels have an upper-left origin, with x right and y down. The increment M[t] maps previous-frame pixels to current-frame pixels. Reference-to-current pose is P[t] = M[t] P[t−1]. The raw-to-target warp is S[t] inverse(P[t]). Clockwise angle is positive. Smoothing uses unwrapped rotation and log scale. See the [architecture](ARCHITECTURE.md) and [derivations](docs/mathematical_background.md).

| Smoother | Temporal behavior | Default |
|---|---|---|
| Moving average | Centered uniform window | Radius 10 frames |
| Gaussian | Centered truncated Gaussian | Radius 10 and σ 4 frames |
| Kalman | Causal position and velocity per channel | q = 30, r = 9 |
| Original | Identity correction | Use zoom 1 for full-frame reference |

The warp composes correction and centered zoom before sampling. Bilinear is the default and nearest is available. The support mask distinguishes true image edges from invalid samples. Fixed 1.12× zoom retains 79.7% area. Sequence-wide `--zoom safe` computes a constant crop that covers the entire clip when feasible and uses future frames.

## Build and test

Install a C++17 compiler, CMake 3.16+, OpenCV 4 development libraries and Python 3. The Python requirements are for data generation, analysis and experiments. The Windows commands below assume the official OpenCV 4.10 archive is extracted under `$env:TEMP` and CMake is on PATH. On the tested machine it was available in the Visual Studio Build Tools installation.

```powershell
python -m pip install -r requirements.txt
$env:PATH="$env:TEMP/opencv/build/x64/vc16/bin;$env:PATH"
cmake -S . -B build -G "Visual Studio 16 2019" -A x64 "-DOpenCV_DIR=$env:TEMP/opencv/build"
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
$exe = "build/Release/stabilize_video.exe"
python tools/test_pipeline.py $exe
```

On Linux, install OpenCV development libraries, then configure with `cmake -S . -B build -DCMAKE_BUILD_TYPE=Release` and build with `cmake --build build --parallel`. The executable is `build/stabilize_video`. Run `ctest --test-dir build --output-on-failure`. GitHub Actions defines the Linux checks. See [local verification](TEST_REPORT.md).

## Reproduce a stabilization run

```powershell
python tools/generate_synthetic_video.py artifacts/quick --case combined --frames 48 --reference
& $exe --input artifacts/quick/input.avi --output artifacts/quick/output.avi --metrics artifacts/quick/frames.csv --method gaussian --zoom 1.12 --visualization artifacts/quick/flow
python tools/evaluate_stabilization.py artifacts/quick/truth.json artifacts/quick/frames.csv
& $exe --help
```

`--benchmark yes` skips encoding and still executes tracking, smoothing, warp and mask measurement. The full experiment regenerates truth, telemetry, sweep results, demo and figures. The real-video command fetches two checksum-pinned public sources. FFmpeg is optional for converting the AVI preview.

```powershell
python tools/run_experiments.py $exe artifacts/experiments
python tools/plot_results.py artifacts/experiments examples/figures
python tools/evaluate_image_quality.py artifacts/experiments/combined | Set-Content -Encoding ascii artifacts/experiments/image_quality.json
python tools/evaluate_real_video.py $exe artifacts/real
python tools/generate_report.py artifacts/experiments artifacts/real/summary.json BENCHMARK_REPORT.md
```

The synthetic comparison video is `artifacts/experiments/demo_synthetic.avi`. The real comparisons are `artifacts/real/pedestrians/demo_real.avi` and `artifacts/real/riding/demo_real.avi`. The `artifacts/` directory is Git-ignored. Measured summaries and experiment commands are in [benchmarks/results](benchmarks/results).

## Results

On 150 frames at 640×480 and 30 FPS, all methods shared a pairwise similarity estimate with 0.0078 px point-transfer RMS and zero fallbacks.

| Configuration | Center jitter (px RMS) | Rotation jitter (° RMS) | Intended position error (px RMS) | Retained area |
|---|---:|---:|---:|---:|
| Original | 8.161 | 0.7474 | 7.079 | 100% |
| Moving average | 0.635 | 0.0387 | 2.759 | 79.7% |
| Gaussian | 0.282 | 0.0106 | 1.290 | 79.7% |
| Kalman | 1.508 | 0.1249 | 7.809 | 79.7% |

Gaussian retained 91.3% of intended low-band motion power. A separate σ=4, radius=20 safe-zoom run retained 90.75% of image area with no border frames. Kalman used zero future frames for smoothing and lagged the intended pan by four frames. The two centered methods used up to 333 ms of look-ahead at this rate.

| Resolution | Mean algorithm time | P95 | Algorithm FPS | Wall FPS |
|---|---:|---:|---:|---:|
| 640×480 | 12.71 ms | 14.21 ms | 78.67 | 64.50 |
| 1280×720 | 24.02 ms | 27.13 ms | 41.63 | 32.51 |
| 1920×1080 | 54.46 ms | 62.09 ms | 18.36 | 14.13 |

Results are medians of three batch repetitions on a Ryzen 7 5700X3D with one OpenCV thread. Timed algorithm stages exclude grayscale conversion and video I/O. Wall FPS includes decode and telemetry, with encoding disabled. The [benchmark methodology](docs/benchmark_methodology.md) defines the timing and crop metrics.

## Where it fails

The flat fixture produced 119 fallbacks over 119 increments. The abrupt impulse caused two fallbacks and severe exposure clipping caused 43. In two public real-video excerpts, the independent ORB apparent-motion proxy **increased** from 1.80 to 2.26 px RMS with pedestrians and from 14.31 to 15.00 px RMS while riding. Forward motion and moving foregrounds can produce estimates that fail or follow scene objects. The real clips have no ground-truth camera trajectory.

The system estimates dominant 2D image motion. It has no inertial, depth, rolling-shutter or ISP model. The CLI has two-pass batch I/O even when using causal smoothing. See the [limitations](docs/limitations.md), [experimental protocol](docs/experiment_design.md) and [dependency and media attribution](ATTRIBUTION.md).
