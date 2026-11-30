# Benchmark methodology

The Gaussian benchmark uses a single configured OpenCV thread with 360 features, 30 FPS synthetic inputs and fixed 1.12× zoom. Each resolution is warmed with one full process run excluded from aggregates, followed by three recorded runs of 120 frames. A fresh process runs each time, so warm-up mainly primes filesystem and system state. Frame zero is included. Effective FPS is 1000 divided by mean measured algorithm-stage time. End-to-end wall throughput divides frames by process wall time.

Tracking starts after grayscale conversion. The sum of the stage timers excludes that conversion, telemetry I/O, two decoding passes and any encoding. Smoothing time is amortized over frames. Warp includes the valid-mask resample. Border timing includes correction preparation and mask counting. Quantiles refer to frame samples within a repetition. A 20 ms process sampler estimates CPU time relative to one logical core and peak RSS, using peak working set on Windows when available. The last sampled CPU total can slightly underestimate utilization. These are batch throughput measurements on one host.

The tested binary was x64 Release using MSVC 19.29.30158.0 and OpenCV 4.10.0. Default compiler optimization included /O2, /Ob2 and /DNDEBUG. The manifest records the measured source revision. See [benchmark report](../BENCHMARK_REPORT.md).
