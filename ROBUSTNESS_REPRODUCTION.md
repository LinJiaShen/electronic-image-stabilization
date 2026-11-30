# Reproduce the robustness experiments

The robustness research snapshot is on `robustness-snapshot`. The baseline snapshot is on `baseline-snapshot`. Original measured revisions and their source-equivalent publication revisions are listed in [experiment provenance](docs/experiment_provenance.md).

The robustness workflow records forward and backward tracking validity, spatial support, candidate and applied transforms, rejection and fallback reasons, feature reset and confidence. Opt-in methods add three-sided edge consensus, gain-controlled compensation, causal average, EMA, adaptive Kalman and fixed-lag Gaussian smoothing. The experiment suite evaluates all B0–B5 variants, separate tracking probes, independent real-video proxies, four geometric models and two synthetic seeds.

## Results

- B0 exactly reproduced rejection states and the eight compared increment and correction coefficients on both baseline real excerpts and the combined synthetic fixture. B5 retained the combined fixture's 0.007822 px transfer RMS and zero fallbacks.
- On held-out textured static-camera footage, B5 reduced artificial center jitter from 2.833 to 0.124 px RMS. B2 alone reduced background transfer RMS from 8.301 to 0.193 px. Multi-object results also improved. The low-texture background remained unresolved.
- Riding fallbacks fell from 109 to 83, but the common ORB center proxy increased. The measured proxy did not improve.
- On the held-out handheld excerpt, matched-crop center RMS was 2.120 px original, 1.199 px with B0 and 1.245 px with B5. All 149 pairs were available, with zero estimator fallbacks. B5 did not improve on B0 here.
- At zero look-ahead on the mixed development fixture, EMA traded higher jitter for two fewer frames of lag and lower path error than causal averaging. The separate fixed-lag rows quantify the effect of future frames.

- [Frozen protocol](docs/research/experiment_protocol.md) and [hypotheses](docs/research/hypotheses.md)
- [Root-cause analysis](docs/research/root_cause_analysis.md) and [ablation design](docs/research/ablation_study.md)
- [Measured benchmarks](ROBUSTNESS_BENCHMARK.md), [negative results](docs/research/negative_results.md), and [17 figures](examples/phase2/README.md)
- [Dependency and media attribution](ATTRIBUTION.md)

## Reproduction

Set up the compiler and OpenCV DLL path as in [README](README.md). Use a separate worktree for the frozen source. Reuse the baseline synthetic fixture under `artifacts/experiments/combined` or regenerate it with the baseline instructions. Baseline real inputs are reused if present and fetched by the existing checksum-pinned helper otherwise.

```powershell
git worktree add --detach ../eis-phase1 baseline-snapshot
cmake -S ../eis-phase1 -B ../eis-phase1/build -G "Visual Studio 16 2019" -A x64 "-DOpenCV_DIR=$env:TEMP/opencv/build"
cmake --build ../eis-phase1/build --config Release
cmake -S . -B build-phase2 -G "Visual Studio 16 2019" -A x64 "-DOpenCV_DIR=$env:TEMP/opencv/build"
cmake --build build-phase2 --config Release
ctest --test-dir build-phase2 -C Release --output-on-failure
$exe = "build-phase2/Release/stabilize_video.exe"
$baseline = "../eis-phase1/build/Release/stabilize_video.exe"
python tools/test_pipeline.py $exe
python tools/run_phase2.py $exe artifacts/phase2/development development --baseline-exe $baseline
python tools/run_phase2.py $exe artifacts/phase2/heldout heldout --baseline-exe $baseline
python tools/phase2_frontends.py artifacts/phase2/development
python tools/report_phase2.py artifacts/phase2 ROBUSTNESS_BENCHMARK.md
python tools/plot_phase2.py artifacts/phase2 examples/phase2
```

The local run reused `build/Release/stabilize_video.exe` from the baseline build and compared status and eight matrix-derived telemetry fields directly. Development measurements used the instrumented working tree against original frozen protocol commit `22bec0f`. The same algorithm was committed in original revision `2fe2f32` and held-out evaluation used a clean Release build. CTest and the three Python tests passed on Windows, including an abrupt-motion regression for identity correction on invalid estimates. Hosted CI was not run.

Comparison clips are generated under `artifacts/phase2/development/pedestrians`, `artifacts/phase2/development/riding`, `artifacts/phase2/heldout/foreground` and `artifacts/phase2/heldout/handheld`, each as `comparison.avi`. Raw CSVs, source checksums and generated fixture truth remain under the ignored artifact tree. The Git numerical summaries preserve failed configurations and support audit without large videos.
