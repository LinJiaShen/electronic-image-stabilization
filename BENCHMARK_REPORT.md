# Benchmark report

Original measured source commit `c36f9fe3d15d6ab8e53c90a266dfa68113e26b3e`. Source-equivalent publication revision `5643401`. Platform `Windows-11-10.0.26300-SP0`. Run protocol in [benchmark methodology](docs/benchmark_methodology.md).

## Combined synthetic fixture

| Method | Center jitter (px RMS) | Angle jitter (° RMS) | Position error (px RMS) | High-band power (px²) | Intended low-band power (%) | Look-ahead (ms) | Retained area (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| original | 8.161 | 0.7474 | 7.079 | 54.48 | 100.0 | 0.0 | 100.0 |
| average | 0.635 | 0.0387 | 2.759 | 4.09 | 80.2 | 333.3 | 79.7 |
| gaussian | 0.282 | 0.0106 | 1.290 | 3.76 | 91.3 | 333.3 | 79.7 |
| kalman | 1.508 | 0.1249 | 7.809 | 5.54 | 140.9 | 0.0 | 79.7 |

The common similarity estimator had 0.0078 px transfer RMS, 0.0103 px origin-translation RMS, 0.00079° rotation RMS, and 0.000023 scale RMS. Mean inlier ratio was 100.0% with 0 fallbacks. All four configurations had zero invalid output area on the comparison clip.

The default Kalman estimate lagged intended pan by 4 frames under the overlap-shift proxy. Gaussian scale trajectory RMS was 0.00134 in scale-ratio units.

## Safe zoom and interpolation

| Gaussian σ (frames) | Safe zoom | Retained area (%) | Center jitter (px RMS) | Border frames |
|---:|---:|---:|---:|---:|
| 1 | 1.0281 | 94.61 | 3.773 | 0 |
| 2 | 1.0457 | 91.46 | 0.640 | 0 |
| 4 | 1.0497 | 90.75 | 0.283 | 0 |
| 8 | 1.0570 | 89.51 | 0.481 | 0 |
| 14 | 1.0632 | 88.46 | 0.698 | 0 |

| Interpolation | Mean PSNR (dB) | Mean SSIM |
|---|---:|---:|
| Bilinear | 29.70 | 0.906 |
| Nearest | 28.37 | 0.885 |

## Robustness

| Case | Transfer RMS (px) | Center jitter (px RMS) | Fallbacks / steps |
|---|---:|---:|---:|
| translation | 0.019 | 0.065 | 0 / 119 |
| rotation | 0.006 | 0.002 | 0 / 119 |
| pan | 0.020 | 0.366 | 0 / 119 |
| zoom | 0.009 | 0.367 | 0 / 119 |
| impulse | 14.756 | 12.780 | 2 / 119 |
| flat | 8.847 | 8.168 | 119 / 119 |
| occlusion | 0.020 | 0.367 | 0 / 119 |
| blur | 0.043 | 0.367 | 0 / 119 |
| blur_2 | 0.141 | 0.378 | 0 / 119 |
| exposure | 0.130 | 0.376 | 0 / 119 |
| exposure_1.5 | 5.402 | 4.776 | 43 / 119 |
| noise | 0.013 | 0.366 | 0 / 119 |
| noise_2 | 0.020 | 0.366 | 0 / 119 |
| shake_0.5 | 0.005 | 0.341 | 0 / 119 |
| shake_2 | 0.013 | 0.421 | 0 / 119 |

## Runtime across resolutions

Median across three timed repetitions after a full warm-up per resolution. Peak RSS is the maximum observed across repetitions.

| Frame size | Mean (ms) | P50 | P95 | P99 | Max | Algorithm FPS | Wall FPS | Decode (ms/frame) | CPU (% of one core) | Peak RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 640x480 | 12.71 | 12.69 | 14.21 | 14.51 | 14.55 | 78.67 | 64.50 | 2.30 | 96 | 23.5 |
| 1280x720 | 24.02 | 23.73 | 27.13 | 29.83 | 30.15 | 41.63 | 32.51 | 5.92 | 98 | 34.8 |
| 1920x1080 | 54.46 | 53.43 | 62.09 | 65.17 | 69.03 | 18.36 | 14.13 | 14.19 | 98 | 55.6 |

## Real-video proxy

| Source | Paired steps / 149 | Fallbacks / 149 | Original center RMS (px) | Gaussian center RMS (px) | Original angle RMS (°) | Gaussian angle RMS (°) |
|---|---:|---:|---:|---:|---:|---:|
| pedestrians | 134 | 23 | 1.80 | 2.26 | 0.285 | 0.375 |
| riding | 68 | 109 | 14.31 | 15.00 | 0.644 | 0.683 |

The apparent-motion proxy increased on both excerpts. The static-camera pedestrian clip contains large moving foreground objects. The riding clip has forward motion and multiple depths, with frequent fallback and low paired support. See [experiment design](docs/experiment_design.md) for proxy caveats and [attribution](ATTRIBUTION.md) for licenses.
