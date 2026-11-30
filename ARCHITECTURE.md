# Architecture
The executable decodes frames, tracks corners, estimates pairwise image motion, composes a trajectory, smooths it and warps original frames once. Python generates independent scene motion and evaluates saved transforms and telemetry.

Pixel centers use x right and y down from the upper left. Column vectors are multiplied on the left. M[t] maps pixels from frame t−1 to frame t. The reference is frame zero, with P[0] = I and P[t] = M[t] P[t−1]. The target S[t] shares the reference. The raw-to-output correction is S[t] inverse(P[t]), preceded by centered zoom when enabled. Positive rotation in image coordinates is clockwise. Angles are unwrapped in radians. Scale is represented by its natural logarithm. Time is frame index divided by nominal FPS. Valid pixels have interpolation support inside the input frame. Indoor parallax, depth and foreground motion can violate the global image-space model. Estimated camera-induced image motion is an approximation to the dominant scene motion. Metric 3D pose requires additional information.

See [ADR 001](docs/adr/001-global-similarity.md).
