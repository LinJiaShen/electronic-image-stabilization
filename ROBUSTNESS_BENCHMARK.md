# Robustness benchmark report

Timing is measured algorithm-stage work on the same Windows host with one OpenCV thread. Decode, encode, grayscale conversion and telemetry I/O are excluded. Development and held-out numerical records are stored in benchmarks/phase2.

## Baseline reproduction

| Fixture | Frames | Largest absolute B0 vs frozen coefficient difference |
|---|---:|---:|
| pedestrians | 150 | 0 |
| riding | 150 | 0 |
| phase1_clean | 150 | 0 |

Clean fixture transfer RMS was 0.007822 px for B0 and 0.007822 px for B5. Fallbacks were 0 and 0.

## Held-out synthetic ablation

Each cell gives center jitter in px RMS and fallback count. Every interval is included.

| Fixture | B0 | B1 | B2 | B3 | B4 | B5 |
|---|---:|---:|---:|---:|---:|---:|
| foreground | 2.833 / 0 | 3.485 / 0 | 0.164 / 0 | 2.707 / 0 | 2.590 / 0 | 0.124 / 0 |
| multi_object | 2.831 / 0 | 3.742 / 0 | 0.094 / 0 | 2.570 / 0 | 2.590 / 0 | 0.076 / 0 |
| low_texture | 2.843 / 0 | 2.843 / 0 | 2.843 / 0 | 2.797 / 0 | 2.603 / 0 | 2.797 / 0 |
| parallax | 5.314 / 0 | 7.236 / 0 | 0.343 / 0 | 3.975 / 0 | 5.782 / 0 | 1.469 / 0 |
| abrupt | 14.308 / 2 | 14.308 / 2 | 14.308 / 2 | 13.895 / 2 | 14.373 / 2 | 13.895 / 2 |
| mixed | 0.340 / 0 | 0.340 / 0 | 0.340 / 0 | 0.418 / 0 | 0.674 / 0 | 0.418 / 0 |
| clipping | 3.714 / 33 | 3.025 / 20 | 3.714 / 33 | 5.351 / 33 | 3.565 / 33 | 5.351 / 33 |
| blur | 0.344 / 0 | 0.341 / 0 | 0.344 / 0 | 1.158 / 0 | 0.672 / 0 | 1.158 / 0 |
| occlusion | 7.183 / 0 | 7.172 / 0 | 0.372 / 0 | 7.153 / 0 | 7.093 / 0 | 1.674 / 0 |
| cut | 0.747 / 1 | 0.747 / 1 | 0.747 / 1 | 1.301 / 1 | 0.894 / 1 | 1.301 / 1 |

### Geometric accuracy and output fidelity

| Fixture | Transfer B0 → B2 (px RMS) | Path B0 → B5 (px RMS) | Rotation jitter B0 → B5 (° RMS) | B5 edge frames | Invalid area B0 → B5 |
|---|---:|---:|---:|---:|---:|
| foreground | 8.301 → 0.193 | 11.090 → 0.141 | 0.041 → 0.007 | 5 | 0.000% → 0.000% |
| multi_object | 8.313 → 0.108 | 11.110 → 0.084 | 0.036 → 0.003 | 21 | 0.000% → 0.000% |
| low_texture | 8.330 → 8.330 | 11.135 → 10.895 | 0.001 → 0.001 | 0 | 0.000% → 0.000% |
| parallax | 5.699 → 0.051 | 5.294 → 1.849 | 0.312 → 0.120 | 1 | 0.000% → 0.000% |
| abrupt | 15.307 → 15.307 | 17.422 → 17.321 | 1.244 → 1.233 | 0 | 0.000% → 0.000% |
| mixed | 0.007 → 0.007 | 1.486 → 1.472 | 0.009 → 0.021 | 0 | 0.000% → 0.000% |
| clipping | 4.129 → 4.129 | 3.818 → 4.893 | 0.311 → 0.442 | 0 | 0.000% → 0.000% |
| blur | 0.076 → 0.076 | 1.484 → 1.652 | 0.010 → 0.088 | 0 | 0.000% → 0.000% |
| occlusion | 11.013 → 0.167 | 12.818 → 1.985 | 0.534 → 0.142 | 22 | 0.000% → 0.000% |
| cut | 0.789 → 0.789 | 1.633 → 1.774 | 0.077 → 0.101 | 0 | 0.000% → 0.000% |
| phase1_clean | 0.008 → 0.008 | 1.290 → 1.291 | 0.011 → 0.033 | 0 | 0.000% → 0.000% |

## Real-video evaluation

All methods use the same 1.12× crop (79.7% area). RMS uses only common valid ORB pairs across all seven runs per clip, in source pixel units. Frame-pair coverage and fallbacks are counted over the full interval.

| Clip | Variant | ORB valid / 149 | Common / 149 | Center RMS | Center acceleration RMS | Angle RMS (°) | Fallbacks | P95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| pedestrians | original | 148 | 147 | 1.165 | 1.402 | 0.079 | 23 | 17.93 |
| pedestrians | B0 | 148 | 147 | 1.448 | 1.414 | 0.081 | 23 | 18.88 |
| pedestrians | B1 | 148 | 147 | 1.385 | 1.378 | 0.069 | 24 | 29.19 |
| pedestrians | B2 | 147 | 147 | 1.448 | 1.200 | 0.054 | 1 | 17.41 |
| pedestrians | B3 | 148 | 147 | 1.781 | 1.772 | 0.249 | 23 | 17.77 |
| pedestrians | B4 | 149 | 147 | 1.444 | 1.326 | 0.065 | 23 | 17.69 |
| pedestrians | B5 | 148 | 147 | 1.674 | 1.386 | 0.080 | 1 | 17.07 |
| riding | original | 71 | 46 | 14.750 | 2.851 | 0.688 | 109 | 22.59 |
| riding | B0 | 65 | 46 | 14.506 | 7.214 | 0.658 | 109 | 21.46 |
| riding | B1 | 69 | 46 | 14.321 | 4.592 | 0.706 | 116 | 35.83 |
| riding | B2 | 76 | 46 | 14.623 | 6.182 | 0.605 | 83 | 22.20 |
| riding | B3 | 69 | 46 | 14.168 | 2.611 | 0.640 | 109 | 24.76 |
| riding | B4 | 75 | 46 | 14.707 | 7.462 | 0.682 | 109 | 22.94 |
| riding | B5 | 65 | 46 | 14.917 | 3.968 | 0.696 | 83 | 23.36 |
| handheld | original | 149 | 149 | 2.120 | 1.851 | 0.081 | 0 | 12.13 |
| handheld | B0 | 149 | 149 | 1.199 | 0.302 | 0.069 | 0 | 12.21 |
| handheld | B1 | 149 | 149 | 1.185 | 0.284 | 0.067 | 0 | 22.57 |
| handheld | B2 | 149 | 149 | 1.199 | 0.302 | 0.069 | 0 | 11.51 |
| handheld | B3 | 149 | 149 | 1.245 | 0.414 | 0.063 | 0 | 12.77 |
| handheld | B4 | 149 | 149 | 1.315 | 0.356 | 0.077 | 0 | 12.57 |
| handheld | B5 | 149 | 149 | 1.245 | 0.414 | 0.063 | 0 | 11.47 |

## Equal-latency temporal comparison

All rows use the same baseline estimates and fixed 79.7% area. Group comparisons by the measured look-ahead column. Lag is the shift minimizing intended-path RMS over overlapping frames.

| Filter | Look-ahead (ms) | Lag (frames) | Center jitter (px) | Angle jitter (°) | Path RMS (px) | High band (px²) | Low power / intended | P95 work (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| causal_average | 0.0 | 5 | 1.166 | 0.050 | 7.508 | 3.363 | 0.874 | 15.65 |
| ema | 0.0 | 3 | 1.556 | 0.121 | 5.355 | 4.682 | 0.863 | 14.92 |
| kalman | 0.0 | 4 | 1.436 | 0.106 | 7.824 | 5.788 | 1.406 | 14.71 |
| adaptive_kalman | 0.0 | 4 | 1.422 | 0.104 | 7.997 | 5.757 | 1.406 | 13.99 |
| lag_1 | 33.3 | 2 | 1.060 | 0.078 | 3.594 | 2.944 | 0.931 | 14.88 |
| lag_3 | 100.0 | 1 | 0.670 | 0.048 | 2.228 | 2.305 | 0.931 | 14.99 |
| lag_5 | 166.7 | 1 | 0.410 | 0.021 | 1.533 | 2.269 | 0.926 | 15.26 |
| gaussian | 333.3 | 0 | 0.342 | 0.009 | 1.545 | 1.881 | 0.914 | 17.14 |

## Motion model validation

All model fits use B0 LK observations, with interleaved tiles held out. Correspondence residuals include foreground points and individual distances are capped at 50 px before calculating RMS. Background point transfer uses independent synthetic truth. Neither fitted residual nor held-out image correspondence residual alone identifies the camera.

| Fixture | Model | DOF | Truth RMS (px) | Held-out RMS / diagonal | Held-out points | Invalid fits |
|---|---|---:|---:|---:|---:|---:|
| mixed | translation | 2 | 2.721 | 0.002886 | 8860 | 0 |
| mixed | similarity | 4 | 0.008 | 0.000096 | 8860 | 0 |
| mixed | affine | 6 | 0.010 | 0.000096 | 8860 | 0 |
| mixed | homography | 8 | 0.013 | 0.000096 | 8860 | 0 |
| foreground | translation | 2 | 8.134 | 0.006590 | 8747 | 0 |
| foreground | similarity | 4 | 8.138 | 0.006589 | 8747 | 0 |
| foreground | affine | 6 | 8.093 | 0.006556 | 8747 | 0 |
| foreground | homography | 8 | 8.083 | 0.006540 | 8747 | 0 |
| parallax | translation | 2 | 9.120 | 0.008751 | 8495 | 0 |
| parallax | similarity | 4 | 5.892 | 0.008141 | 8495 | 0 |
| parallax | affine | 6 | 6.013 | 0.008137 | 8495 | 0 |
| parallax | homography | 8 | 5.980 | 0.008115 | 8495 | 0 |

## Isolated tracking frontend experiments

Development-only pairwise fits on the first 64 steps, with separate Python instrumentation. Each invalid fit is scored as identity.

| Fixture | Frontend | Transfer RMS (px) | Candidates | Fallbacks | ORB recoveries |
|---|---|---:|---:|---:|---:|
| foreground | lk_pairwise | 5.359 | 357.8 | 0 | 0 |
| foreground | no_grid | 7.801 | 350.2 | 0 | 0 |
| foreground | lower_quality | 5.359 | 357.8 | 0 | 0 |
| foreground | higher_quality | 5.359 | 357.8 | 0 | 0 |
| foreground | larger_window | 5.566 | 359.3 | 0 | 0 |
| foreground | deeper_pyramid | 5.359 | 357.8 | 0 | 0 |
| foreground | adaptive_window | 5.520 | 358.1 | 0 | 0 |
| foreground | orb | 8.238 | 623.0 | 0 | 0 |
| foreground | orb_recovery | 5.359 | 357.8 | 0 | 0 |
| abrupt | lk_pairwise | 18.374 | 346.2 | 2 | 0 |
| abrupt | no_grid | 18.374 | 338.4 | 2 | 0 |
| abrupt | lower_quality | 18.374 | 346.2 | 2 | 0 |
| abrupt | higher_quality | 18.374 | 346.2 | 2 | 0 |
| abrupt | larger_window | 18.374 | 347.5 | 2 | 0 |
| abrupt | deeper_pyramid | 18.374 | 346.1 | 2 | 0 |
| abrupt | adaptive_window | 18.374 | 346.7 | 2 | 0 |
| abrupt | orb | 0.196 | 632.8 | 0 | 0 |
| abrupt | orb_recovery | 0.045 | 360.6 | 0 | 2 |
| clipping | lk_pairwise | 4.134 | 133.9 | 22 | 0 |
| clipping | no_grid | 4.256 | 132.7 | 23 | 0 |
| clipping | lower_quality | 4.134 | 133.9 | 22 | 0 |
| clipping | higher_quality | 4.134 | 133.9 | 22 | 0 |
| clipping | larger_window | 3.618 | 165.2 | 15 | 0 |
| clipping | deeper_pyramid | 4.259 | 133.5 | 23 | 0 |
| clipping | adaptive_window | 4.079 | 143.7 | 21 | 0 |
| clipping | orb | 3.556 | 297.8 | 14 | 0 |
| clipping | orb_recovery | 2.924 | 209.5 | 10 | 12 |
