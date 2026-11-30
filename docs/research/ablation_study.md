# Robustness ablation study

| Variant | Intervention |
|---|---|
| B0 | Frozen production behavior, Gaussian radius 10 and σ 4 |
| B1 | 31-pixel LK window, deeper pyramid and fresh features |
| B2 | Three-sided edge-supported fallback or alternative hypothesis |
| B3 | Confidence-gated correction with baseline geometry and Gaussian |
| B4 | Three-frame fixed-lag Gaussian with ten history frames |
| B5 | Edge geometry and confidence gating, with baseline LK and Gaussian |

All ablations retain the same fixed centered zoom. The diagnostic B0 exposes additional fields and was compared directly with a Baseline executable. B2 retains accepted inliers for subsequent tracking, so its geometry changes the state naturally seen on the next frame. It does not change LK configuration. B5 was fixed before running held-out fixtures. Its name denotes the combined hypothesis evaluated, and the evaluation reports variants that outperform it as well as regressions.

## Geometry

The default global fit is unchanged. At less than 85% global consensus, the edge variant considers the outer 20% of the reference image on each side. It requires the existing 45% fractional support and residual/plausibility gates within this restricted pool, at least 18 inliers, at least 15% hull area, and at least four supporting inliers on each of three sides. If the global fit passed, edge replaces it only if the two matrices differ by over 2 px at one of four near-corner probes under default threshold. When used, the logged fit ratio, inlier count, hull and residual describe the fit cohort. Retention of inlier tracks uses the selected transform re-scored against the full candidate pool. Outer-region coherence is a background prior. A large foreground crossing the perimeter, parallax or feature sparsity can violate it.

| Model | DOF and mathematical minimum | Degeneracy and extrapolation |
|---|---|---|
| Translation | 2, one match | Fixed linear part cannot represent rotation or zoom. Evaluated by exhaustive offset consensus with quadratic trial cost. |
| Similarity | 4, two distinct matches | Coincident or near-coincident samples do not constrain angle or scale. Orientation-preserving and uniform scale. |
| Affine | 6, three noncollinear matches | Collinear or concentrated points poorly constrain shear and anisotropic scale, which can visibly distort the scene. |
| Homography | 8, four in general position | Collinear points are degenerate. Projective denominator can approach zero away from support. Larger samples make robust search costlier at a fixed inlier ratio. |

The comparison uses spatially interleaved held-out observations, normalized by the image diagonal, and known background geometry. Minimum fit support is six for all models. It is an offline comparison. Production corrections remain similarities.

## Confidence and latency

The heuristic confidence is the minimum of 1, support fraction divided by 0.7, hull area fraction divided by 0.35, inverse (1 + FB error in px), and inverse (1 + 0.5 × residual RMS in px). An invalid fit gives zero. B3 and B5 scale the center-relative translation, angle and log scale of the **correction**, without changing the pose update or zoom. They emit identity correction on invalid steps. The recovery envelope increments by 0.2 per subsequent valid step. This bounds the return of correction after failure and permits an immediate drop on loss. It cannot recover an unobserved increment or guarantee a continuous warp transition at the failure boundary.

Adaptive Kalman uses effective R / max(0.1, confidence)². This represents lower measurement trust and is a heuristic, since tracking confidence is not a calibrated noise probability. EMA uses α = 1 − exp(−1/σ). Causal average clips to history including the present. Fixed-lag Gaussian retains the ten-frame history with truncated future. Centered Gaussian allows ten future frames. Only the fit and smoothing dependency is causal where indicated. The executable still decodes in two passes.

## Independent frontend probe

The development-only Python probe independently varied grid, corner-score threshold, window, pyramid depth and a previous-motion adaptive window. The C++ development runs additionally varied FB tolerance and separation. Pairwise ORB recovery rescued both abrupt-motion failures over 64 steps and cut the clipping probe's 22 failures to 10, with lower background transfer error. ORB-only was worse than pairwise LK on the moving-foreground probe despite returning more matches. The independent recovery result supports further testing with production gates and held-out inputs before integrating it. Its Python timing is separate from C++ stage timing.
