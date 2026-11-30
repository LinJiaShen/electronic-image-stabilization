"""Score estimated increments and effective trajectories against fixture truth."""

import csv
import json
from pathlib import Path

import numpy as np

STAGES = ("detect_ms", "track_ms", "estimate_ms", "compose_ms", "smooth_ms",
          "border_ms", "warp_ms")


def matrices(x, y, theta, log_scale):
    a = np.exp(log_scale) * np.cos(theta)
    b = np.exp(log_scale) * np.sin(theta)
    zero, one = np.zeros_like(a), np.ones_like(a)
    return np.stack((a, -b, x, b, a, y, zero, zero, one), axis=-1).reshape(-1, 3, 3)


def spectrum(values, fps):
    """One-sided DFT bin power with Parseval normalization and removed mean."""
    count = len(values)
    fft = np.fft.rfft(values - values.mean(axis=0), axis=0)
    power = np.abs(fft / count) ** 2
    power[1:(-1 if count % 2 == 0 else None)] *= 2
    return np.fft.rfftfreq(count, d=1 / fps), power


def rms(values):
    return float(np.sqrt(np.mean(np.square(values))))


def angles(matrix):
    return np.unwrap(np.arctan2(matrix[:, 1, 0], matrix[:, 0, 0]))


def centroid(matrix, size):
    point = np.array([(size[0] - 1) / 2, (size[1] - 1) / 2, 1])
    return (matrix @ point)[:, :2] - point[:2]


def evaluate(truth_path, metrics_path):
    truth = json.loads(Path(truth_path).read_text(encoding="utf-8"))
    with open(metrics_path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != len(truth["frames"]) or len(rows) < 2:
        raise ValueError("Expected at least two telemetry rows and one row per fixture frame")

    def column(key):
        return np.array([float(row[key]) for row in rows])

    size = truth["width"], truth["height"]
    applied = np.array([frame["applied"] for frame in truth["frames"]])
    intended = np.array([frame["intended"] for frame in truth["frames"]])
    exact = applied[1:] @ np.linalg.inv(applied[:-1])
    estimated = matrices(*(column(key)[1:] for key in ("dx", "dy", "dtheta", "dlog_scale")))
    correction = matrices(*(column(f"correction_{key}")
                            for key in ("x", "y", "theta", "log_scale")))
    effective = correction @ applied
    points = np.array([[fx * (size[0] - 1), fy * (size[1] - 1), 1]
                       for fx in (.1, .5, .9) for fy in (.1, .5, .9)]).T
    transfer = np.linalg.norm(((estimated - exact) @ points)[:, :2, :], axis=1)
    translation_error = np.linalg.norm(estimated[:, :2, 2] - exact[:, :2, 2], axis=1)
    rotation_error = np.rad2deg(angles(estimated) - angles(exact))
    scale_error = np.linalg.norm(estimated[:, :2, 0], axis=1) - np.linalg.norm(exact[:, :2, 0], axis=1)
    center = centroid(effective, size)
    intended_center = centroid(intended, size)
    residual = center - intended_center
    rotation = np.rad2deg(angles(effective) - angles(intended))
    residual_step = np.linalg.norm(np.diff(residual, axis=0), axis=1)
    intended_step = np.linalg.norm(np.diff(intended_center, axis=0), axis=1)
    frequency, power = spectrum(center, truth["fps"])
    _, intended_power = spectrum(intended_center, truth["fps"])
    high = frequency >= 3
    low = (frequency > 0) & (frequency <= 1.5)
    scale = np.linalg.norm(effective[:, :2, 0], axis=1)
    intended_scale = np.linalg.norm(intended[:, :2, 0], axis=1)
    lags = range(-min(12, len(rows) // 4), min(12, len(rows) // 4) + 1)
    lag = min(lags, key=lambda k: rms((center[k:] - intended_center[:-k]) if k > 0 else
                                       (center[:k] - intended_center[-k:]) if k < 0 else residual))
    stages = {key: column(key) for key in STAGES}
    total = sum(stages.values())
    stats = dict(
        frames=len(rows), width=size[0], height=size[1], fps=truth["fps"],
        transfer_px=rms(transfer), translation_error_px=rms(translation_error),
        rotation_error_deg=rms(rotation_error), scale_error=rms(scale_error),
        inlier_ratio=float(column("inlier_ratio")[1:].mean()),
        failures=sum(row["status"] != "ok" for row in rows[1:]),
        trajectory_px=rms(np.linalg.norm(residual, axis=1)),
        translation_jitter_px=rms(residual_step), rotation_jitter_deg=rms(np.diff(rotation)),
        motion_acceleration_px=rms(np.linalg.norm(np.diff(center, n=2, axis=0), axis=1))
        if len(rows) > 2 else None,
        intended_step_px=rms(intended_step), scale_trajectory_error=rms(scale - intended_scale),
        lag_frames=lag if rms(intended_center) > 1e-6 else None,
        high_power_px2=float(power[high].sum()),
        low_power_ratio=float(power[low].sum() / intended_power[low].sum())
        if intended_power[low].sum() > 1e-9 else None,
        retained_area=float(column("retained_area").mean()),
        invalid_area=float(column("invalid_area").mean()),
        border_frames=int(np.count_nonzero(column("invalid_area"))),
        zoom=float(column("zoom")[0]), zoom_std=float(column("zoom").std()),
        required_zoom=float(column("required_zoom").max()),
        lookahead_ms=1000 * column("lookahead_frames")[0] / truth["fps"],
        crop_lookahead_ms=1000 * float(rows[0].get("crop_lookahead_frames", 0)) / truth["fps"]
        if "crop_lookahead_frames" in rows[0] else None,
        mean_ms=float(total.mean()), p50_ms=float(np.percentile(total, 50)),
        p95_ms=float(np.percentile(total, 95)),
        p99_ms=float(np.percentile(total, 99)) if len(rows) >= 100 else None,
        max_ms=float(total.max()), algorithm_fps=float(1000 / total.mean()),
        decode_ms=float(column("decode_ms").mean()), encode_ms=float(column("encode_ms").mean()),
        stages={key: float(value.mean()) for key, value in stages.items()})
    return stats, dict(rows=rows, center=center, intended_center=intended_center,
                       rotation=rotation, residual=residual, transfer=transfer,
                       rotation_error=rotation_error, translation_error=translation_error,
                       scale_error=scale_error, frequency=frequency, power=power, scale=scale,
                       intended_scale=intended_scale, angle=np.rad2deg(angles(effective)),
                       intended_angle=np.rad2deg(angles(intended)), total=total)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("truth", type=Path)
    parser.add_argument("metrics", type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.truth, args.metrics)[0], indent=2))
