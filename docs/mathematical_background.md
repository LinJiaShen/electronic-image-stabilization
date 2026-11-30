# Mathematical background

## Tracking and fitting

Shi–Tomasi ranks a patch by the smaller eigenvalue of its gradient second-moment matrix. A strong score means that gradients constrain displacement in both directions. Lucas–Kanade linearizes brightness constancy to solve a patch least-squares system, with a pyramid for larger observed displacement. The tracker rejects failed, off-image and forward–backward inconsistent tracks. Surviving inliers are reused and the 4×4 tiling replenishes underfilled areas.

Given a point x, the similarity increment has the form x' = s R(θ) x + t, with s > 0. A translation fit uses only t and enumerates one-correspondence hypotheses. Similarity uses OpenCV's partial-affine RANSAC and refinement. Gates require at least six inliers, 45% support, 1.5% convex-hull coverage and RMS residual at most 80% of the inlier threshold. The default threshold is 2 px. Pairwise bounds are 0.25 rad rotation, 0.15 absolute log scale and 25% of the image diagonal in center displacement. On rejection an identity increment holds pose and corners are redetected. Missing motion during that interval is unrecovered.

A full affine model also permits shear and anisotropic scaling. A homography adds projective terms and can describe a plane or a pure camera rotation under suitable geometric assumptions. Neither richer model resolves multiple independently moving depths using one transform. The implemented similarity trajectory cannot represent their additional degrees of freedom.

## Trajectory and correction

With an image coordinate X in the reference frame, raw position is P[t] X and desired position is S[t] X. Eliminating X gives C[t] = S[t] inverse(P[t]). Composition is P[t] = M[t] P[t−1]. An origin-relative translation changes under multiplication by rotation or scale. The smoother extracts absolute origin translation, continuously unwrapped angle and log scale. Exponentiating filtered log scale preserves positivity.

The final forward affine warp is Z C[t], with Z centered at the image midpoint. Nearest and linear interpolation are supported. Warping float ones under identical sampling measures complete interpolation support, including fractional border weights. For safe crop, map the zoom center back to source and compute the maximum inverse-affine extent along each axis for the output rectangle. The zoom is the maximum ratio of that extent to the available center-to-edge distance. A centered crop cannot cover frames whose back-mapped center falls outside the source. Area retained by the zoom is 1/z² and linear retention is 1/z.

## Temporal filters

Centered box and truncated Gaussian filters use [t−r,t+r], clip at both ends and normalize available weights. The interior box frequency response is sin((2r+1)ω/2) / ((2r+1) sin(ω/2)). Its zeros and sidelobes attenuate different shake frequencies unevenly. Gaussian coefficients are exp(−k²/(2σ²)) normalized over the finite radius. The corresponding response is their discrete Fourier transform. Edge clipping makes both filters time-varying near boundaries. The default radius is 10 frames and Gaussian standard deviation is 4 frames. The experiments compare these settings and vary Gaussian bandwidth with radius 20.

For each normalized coordinate u, the Kalman state is [u, velocity] and the measurement model is H = [1,0]. A = [[1,dt],[0,1]]. White continuous-time acceleration with density q gives Q = q [[dt³/3,dt²/2],[dt²/2,dt]], and R = [r]. The prior mean is the first observation with zero velocity, with covariance diag(r,100r). Angle and log scale use 0.003 units per normalized pixel-equivalent as an engineering assumption. The default assumes measurement standard deviation 3 normalized units and acceleration density 30. These values describe filter tuning, rather than calibrated sensor noise. The case study sweeps q in {3,30,300} and r in {1,9,36}. Larger q/r tends to follow rapid motion more closely. Causal filtering can lag or overshoot curved intended motion. The update has no future-frame dependency with fixed zoom. The current executable still runs as a two-pass batch application.
