# Experiment provenance

The records preserve the original measured or protocol identifiers. The adjacent publication revision identifies the corresponding archived source after a documentation-only history export. Publication hashes identify equivalent source snapshots and were never used to label the original measurement runs.

| Snapshot | Original revision | Publication revision |
|---|---|---|
| Robustness development protocol base | `22bec0fcf08a5445c525d38a0f1391d32e4d97c8` | `17a1da503ab2ddc8a8f2f3a696ca38845c86d367` |
| Robustness algorithm implementation | `2fe2f32575a292f364116517cb35965a792c1354` | `8f6b63f60be7a76c42728394717b27454b5926b1` |
| Baseline delivery | `7e7f90886494499daca4e3da3acb83aaffe83e49` | `8a746829b78409821eea633e655fdf1ae54b276d` |
| Robustness held-out source | `acda5d7911c75a59279ba9f9976a4b58913302ed` | `be5ad6abf2d47a82d2558086d0df7648ce4c3430` |
| Robustness delivery | `c307e5f5de0cb0e5d201e15a5588173815891a46` | `3afc193b19adceed6464dc350b4df896077c2536` |
| Baseline measured source | `c36f9fe3d15d6ab8e53c90a266dfa68113e26b3e` | `b4c9c1111c515e9be7b13b818f07b83a877d4a2c` |
| Publication review source | `f4caf4ded577404debe3a1b1632e2cfcf0b33291` | `f8ce2cd047cfe0cf6c08bea1b288ee75f5d74110` |

Robustness development measurements used an instrumented working tree based on the recorded protocol revision. The algorithm was subsequently recorded at the implementation revision in the table. Robustness held-out measurements used a clean Release build. The full machine-readable mapping is available in [revision-map.tsv](../benchmarks/revision-map.tsv).
