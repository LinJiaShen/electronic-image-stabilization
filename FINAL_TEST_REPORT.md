# Final verification report

## Local Release verification

The estimator validates finite input correspondences and positive image dimensions before fitting. CTest covers both invalid inputs. Edge-supported fitting and confidence control require explicit selection.

Build host was Windows x64, MSVC 19.29.30158, OpenCV C++ 4.10.0 and Python 3.12.4. The [README](README.md) lists the executed build and quick-start commands.

| Check | Actual result |
|---|---|
| Clean Release configure and build | Library, CLI and CTest executable built in `build-publication` |
| CTest | 1/1 passed, including transforms, edge consensus, invalid geometry, smoothing and warp support |
| Python tests | 3/3 passed, including Robustness look-ahead and invalid-step confidence correction |
| Synthetic smoke | Four configurations emitted telemetry, summary and demo with zero fallbacks |
| README quick start | 48 output frames, flow image, CSV, zero fallbacks and 0.00869 px point-transfer RMS |
| Archived baseline compatibility | Combined, pedestrian and riding cases reproduced archived rejection states and the eight checked increment and correction coefficients within 1e−8 |
| README numerical claims | Checked headline values, ablations, temporal metrics and repeated-run runtime medians against the recorded benchmark records |
| Documentation and previews | Validated local relative targets and decoded all four GIFs. Each new preview is under 1.3 MB and samples the complete evaluated interval. |

Linux verification was unavailable in the local environment. No WSL distribution or compatible container CLI was available. The Linux GitHub Actions workflow is present, and hosted execution is unverified.

## Upload review

- Reviewed transform direction, motion composition, error propagation, invalid fits, tracking resets, confidence gating, warp support, and crop semantics against implementation and tests. The CLI computes causal trajectories where selected and still uses two decode passes.
- Scanned reachable Git content and commit metadata for credential patterns, personal email patterns and workstation paths. Reviewed tracked project contents and media provenance. No matching secrets or machine-specific paths were detected. Credential-pattern checks supplement source review and cannot prove the absence of every possible secret.
- Verified build products, decoded source videos and generated AVI comparisons are excluded from tracked content. Historical and new GitHub GIFs and measured figures are deliberate assets. The largest tracked file is the existing synthetic preview at approximately 2.12 MB.
- Matched public-source attributions to [media notices](ATTRIBUTION.md). Third-party libraries are installed separately. This candidate contains no owner-selected source license.

## Source-equivalent export verification

- The separate export built cleanly on Windows with MSVC and OpenCV 4.10.0. CTest passed 1/1, Python passed 3/3, and the four-configuration synthetic smoke produced its AVI and JSON summary with zero fallbacks.
- Git blob comparisons verified identical source, build definitions, tests, workflows and historical benchmark files for all seven mapped revision pairs. The manifest updates add the equivalent publication IDs alongside original identifiers and preserve the recorded inputs and results. See [experiment provenance](docs/experiment_provenance.md).
- Hosted verification for this export is pending a workflow run on its own commit.
