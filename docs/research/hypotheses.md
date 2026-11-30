# Robustness hypotheses

1. Consensus failure can occur with plentiful, forward–backward consistent tracks. Spatial background constraints may help when moving foregrounds dominate.
2. Enlarging the LK search may recover larger displacement, but cannot turn parallax into a single global motion.
3. A rejected increment loses observability of camera displacement. Tapering the correction around rejection can reduce harmful jumps without claiming to recover missing pose.
4. Causal filters trade shake suppression against intended-motion lag. Compare at equal future-frame budget first.
5. Affine and projective models may fit better on training matches while degrading geometry away from support. Compare on held-out points.
