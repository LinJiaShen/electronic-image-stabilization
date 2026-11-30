# Baseline implementation and reproduction

## Implementation and verification

- [Architecture and mathematical conventions](ARCHITECTURE.md) describe the C++ library, CLI and independent Python tools. [Mathematical background](docs/mathematical_background.md) derives the warp and gives the Kalman model and zoom calculation.
- [README](README.md) contains exact build, test, demo and reproduction commands. [Test report](TEST_REPORT.md) records local verification and hosted CI status.
- [Benchmark report](BENCHMARK_REPORT.md) contains the measured method comparison, safe-crop trade-off, matched-reference image quality, robustness, real proxies and repeated performance benchmarks. Full numerical summaries and run manifests are in [benchmarks/results](benchmarks/results).
- [Figure inventory](examples/README.md) catalogs the 15 plots. The local demos are `artifacts/experiments/demo_synthetic.avi`, `artifacts/real/pedestrians/demo_real.avi`, and `artifacts/real/riding/demo_real.avi`. The tracked preview is [examples/preview.gif](examples/preview.gif).

## Findings and limits

On the combined fixture Gaussian achieved 0.282 px center jitter versus 8.161 px raw. A separate safe-crop run produced 0.283 px at 90.75% retained area. Kalman had zero future-frame dependency with fixed zoom and a measured four-frame pan lag in the comparison. The stationary, foreground-heavy pedestrian excerpt and moving riding excerpt both showed worse ORB proxies. The global similarity model, feature scarcity and lost-motion handling explain why synthetic gains alone are insufficient evidence for general footage.

[Limitations](docs/limitations.md) cover deferred ORB stabilization, affine/homography comparisons, adaptive crop, streaming, inertial methods and rolling-shutter handling. [Attribution](ATTRIBUTION.md) records media terms and dependency credits.
