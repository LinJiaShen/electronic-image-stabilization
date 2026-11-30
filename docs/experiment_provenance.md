# Experiment provenance

The records preserve the original measured or protocol identifiers. The adjacent publication revision identifies the corresponding archived source after a documentation-only history export. Publication hashes identify equivalent source snapshots and were never used to label the original measurement runs.

| Snapshot | Original revision | Publication revision |
|---|---|---|
| Robustness development protocol base | `22bec0fcf08a5445c525d38a0f1391d32e4d97c8` | `e23f4c854325df94732efa2408d4b322382916cf` |
| Robustness algorithm implementation | `2fe2f32575a292f364116517cb35965a792c1354` | `221c7881e9558e56e5abc7f3b8abd81558c9ec8d` |
| Baseline delivery | `7e7f90886494499daca4e3da3acb83aaffe83e49` | `17d971f528116490c0722a6c8d5f2e54486d8016` |
| Robustness held-out source | `acda5d7911c75a59279ba9f9976a4b58913302ed` | `038200d8e40ecf7258b7b06f0352b5504a272a1a` |
| Robustness delivery | `c307e5f5de0cb0e5d201e15a5588173815891a46` | `ffbe6382bc909445009272f34dde1a63fbbbd5da` |
| Baseline measured source | `c36f9fe3d15d6ab8e53c90a266dfa68113e26b3e` | `5643401c4a97a8455e8369b8d179dba3ec2d58c9` |
| Publication review source | `f4caf4ded577404debe3a1b1632e2cfcf0b33291` | `ee886ee264118b8e7c9058e84750b583ec695e8a` |

Robustness development measurements used an instrumented working tree based on the recorded protocol revision. The algorithm was subsequently recorded at the implementation revision in the table. Robustness held-out measurements used a clean Release build. The full machine-readable mapping is available in [revision-map.tsv](../benchmarks/revision-map.tsv).
