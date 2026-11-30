# Figure inventory

Generate every figure with `python tools/plot_results.py artifacts/experiments examples/figures` after the full experiment. Commands and measured source revision are recorded in `benchmarks/results/manifest.json`.

| Figure | Evidence |
|---|---|
| [01 Architecture](figures/01_architecture.png) | Implemented data flow |
| [02 Feature tracking](figures/02_tracking.png) | Combined fixture, frame with most rejected tracks among accepted fits |
| [03 RANSAC](figures/03_ransac.png) | Occlusion fixture, successful fit with the most rejected tracks |
| [04 Estimation accuracy](figures/04_estimation_accuracy.png) | Combined fixture ground-truth increments |
| [05 Trajectory](figures/05_trajectory.png) | Estimated path and the three filtered targets |
| [06 Method comparison](figures/06_method_comparison.png) | Center step, angle step and position error |
| [07 Residual distribution](figures/07_residual_distribution.png) | Distribution of differenced residuals |
| [08 Spectrum](figures/08_spectrum.png) | One-sided center-displacement power |
| [09 Kalman sensitivity](figures/09_kalman_sensitivity.png) | Nine q/r configurations |
| [10 Field of view](figures/10_field_of_view.png) | Five smoothing strengths with constant safe zoom |
| [11 Zoom timeline](figures/11_zoom_timeline.png) | Required per-frame and applied fixed zoom |
| [12 Robustness](figures/12_robustness.png) | Degraded synthetic scenes |
| [13 Runtime breakdown](figures/13_runtime_breakdown.png) | Timed stages and latency quantiles at VGA |
| [14 Resolution scaling](figures/14_resolution_scaling.png) | Repeated measurements at three resolutions |
| [15 Failure cases](figures/15_failure_cases.png) | Flat image and impulse with ground truth and fallback markers |

`preview.jpg` is frame 27 of the synthetic demo. The GitHub GIF was derived using `ffmpeg -v error -y -i artifacts/experiments/demo_synthetic.avi -vf "fps=7,scale=600:-2:flags=lanczos" examples/preview.gif`. Full demonstration AVIs are generated locally as documented in [README](../README.md).
