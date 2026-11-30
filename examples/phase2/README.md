# Robustness figure inventory

Run `python tools/plot_phase2.py artifacts/phase2 examples/phase2` after both splits complete. Figures use saved traces and measured summaries.

| Figure | Evidence |
|---|---|
| [01 Fallback reasons](01_fallback_reasons.png) | Reason codes for all real steps |
| [02 Failure timeline](02_failure_timeline.png) | Rejected frame indices |
| [03 Tracking timeline](03_tracking_timeline.png) | Candidate flow stages and similarity consensus on riding |
| [04 Spatial coverage](04_spatial_coverage.png) | Selected fit inlier hull |
| [05 Optical flow failures](05_optical_flow_failures.png) | Representative B0 failure frames |
| [06 Motion models](06_motion_models.png) | Independent nine-point geometric errors |
| [07 Estimation robustness](07_estimation_robustness.png) | Ground-truth transfer by case |
| [08 Foreground rejection](08_foreground_rejection.png) | Artificial motion with a static camera |
| [09 Real-video proxy](09_real_proxy.png) | Common-pair ORB apparent center RMS |
| [10 Coverage](10_coverage.png) | Valid proxy and tracker counts |
| [11 Kalman sensitivity](11_kalman_sensitivity.png) | Predeclared q/r grid |
| [12 Stability versus lag](12_stability_lag.png) | Intended-motion delay |
| [13 Stability versus look-ahead](13_stability_lookahead.png) | Future-frame budget |
| [14 Stability versus field of view](14_stability_fov.png) | Safe-crop sweep |
| [15 Runtime](15_runtime.png) | Mean stage work by variant |
| [16 Ablation](16_ablation.png) | Intervention-specific center-jitter comparisons |
| [17 Held-out results](17_heldout.png) | Intended-path error on all novel synthetic cases |
