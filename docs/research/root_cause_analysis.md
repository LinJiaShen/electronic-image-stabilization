# Robustness root-cause analysis

Baseline evidence comes from both full 150-frame traces in artifacts/real and their frozen summaries. The pedestrian and riding clips fail 23 and 109 times respectively. Every failure was logged as insufficient_inliers. Pedestrian failures averaged 245.8 candidate tracks, 0.195 px accepted-track round trip error and 0.390 consensus fraction, versus 315.4, 0.097 px and 0.756 when accepted. Riding failures averaged 258.8 tracks, 0.223 px and 0.345 consensus fraction, versus 254.8, 0.239 px and 0.514 when accepted. The baseline threshold is 0.45. Baseline failure-row coverage and residual were left at zero because the code returned early, so those zeros cannot support a spatial diagnosis.

These measurements verify consensus breakdown with many locally consistent tracks. They do not establish that the rejected fit is camera motion. Static-camera footage visibly has large moving pedestrians. Riding includes forward translation through a 3D scene and likely multiple depth-dependent motions. Occlusion, blur, and displacements can still contribute to particular events. Low texture alone is inconsistent with the riding aggregate. Threshold relaxation lacks independent support. Composition tests give no indication of a warp-direction defect. Holding the accumulated pose across a rejected increment loses the missing motion. Centered smoothing can still apply a nonidentity correction while the tracker is invalid.

Ranked tests are spatially distributed edge consensus, confidence-controlled correction, then wider LK and fresh replenishment. A richer global model is an offline diagnostic because it can overfit foreground or poorly observed regions.

## Instrumented reproduction

| Clip and outcome | Forward valid | Backward valid | FB-filtered candidates | Candidate hull | Fit inlier hull | Fit RMS (px) |
|---|---:|---:|---:|---:|---:|---:|
| Pedestrians accepted | 354.8 | 353.7 | 315.4 | 0.936 | 0.905 | 0.373 |
| Pedestrians rejected | 323.5 | 320.3 | 245.8 | 0.927 | 0.829 | 0.562 |
| Riding accepted | 330.2 | 316.4 | 254.8 | 0.743 | 0.463 | 1.099 |
| Riding rejected | 333.9 | 318.8 | 258.8 | 0.761 | 0.374 | 1.115 |

These are means from instrumented B0. Hulls are fractions of image area. Riding's rejected fits had candidate coverage comparable to accepted fits, with smaller inlier hulls and lower consensus. The first failure image in each clip shows heterogeneous optical flow. The selected edge alternative reduced counts to 1 and 83 failures, but neither result proves the newly accepted fits represent metric camera motion. On riding, the common-pair center RMS increased from 14.506 to 14.623 px for edge fitting alone.

The amended evaluation observes visibly more stable upper-scene structure in the pedestrian input and uses identical fixed zoom and common frame pairs across variants. The remaining deterioration even within that region is consistent with harmful warps and with detector or residual foreground sensitivity. With only 46 common riding steps, the independent proxy cannot establish what happened across most of that sequence.

Telemetry records valid forward tracks, backward-valid among forward-valid tracks, accepted FB correspondences, hulls, residual, candidate and applied transform, reset state, fallback code, fit cohort, correction center displacement and confidence gain. The fallback code identifies the executed policy, for example `hold_pose_insufficient_inliers`. On cut or low-observability intervals the frame-to-frame method has no reliable reference linking the two sides. The emitted pose hold preserves continuity of the estimate but loses information about intervening camera displacement.
