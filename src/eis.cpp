#include "eis/eis.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <limits>
#include <opencv2/calib3d.hpp>
#include <opencv2/imgproc.hpp>
#include <opencv2/video/tracking.hpp>
#include <stdexcept>

namespace eis {
namespace {
using Clock = std::chrono::steady_clock;
double Elapsed(Clock::time_point start) {
  return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}
bool Inside(const cv::Point2f& p, cv::Size size) {
  return p.x >= 0 && p.y >= 0 && p.x < size.width && p.y < size.height;
}
}  // namespace

Matrix Compose(const Pose& p) {
  const double a = std::exp(p[3]) * std::cos(p[2]);
  const double b = std::exp(p[3]) * std::sin(p[2]);
  return {a, -b, p[0], b, a, p[1], 0, 0, 1};
}

Pose Decompose(const Matrix& m, double last_angle) {
  const double angle = std::atan2(m(1, 0), m(0, 0));
  return {m(0, 2), m(1, 2), last_angle + std::remainder(angle - last_angle, 2 * CV_PI),
          std::log(std::hypot(m(0, 0), m(1, 0)))};
}

Matrix Correction(const Matrix& raw, const Matrix& target) { return target * raw.inv(); }

Matrix Zoom(cv::Size size, double zoom) {
  return Compose(
      {(1 - zoom) * (size.width - 1) / 2, (1 - zoom) * (size.height - 1) / 2, 0, std::log(zoom)});
}

Motion Estimate(const std::vector<cv::Point2f>& from, const std::vector<cv::Point2f>& to,
                cv::Size size, const Options& options) {
  Motion result;
  result.from = from;
  result.to = to;
  result.status = "too_few_tracks";
  if (from.size() < 6 || from.size() != to.size()) return result;
  Matrix candidate = Matrix::eye();
  result.mask.assign(from.size(), 0);
  if (options.translation) {
    // Enumerate single-point translation hypotheses deterministically.
    int best = 0;
    cv::Point2f offset;
    for (size_t i = 0; i < from.size(); ++i) {
      const cv::Point2f hypothesis = to[i] - from[i];
      int support = 0;
      for (size_t j = 0; j < from.size(); ++j) {
        const auto error = to[j] - from[j] - hypothesis;
        support += error.dot(error) <= options.threshold * options.threshold;
      }
      if (support > best) {
        best = support;
        offset = hypothesis;
      }
    }
    cv::Point2d sum;
    for (size_t j = 0; j < from.size(); ++j) {
      if (cv::norm(to[j] - from[j] - offset) <= options.threshold) {
        sum += cv::Point2d(to[j] - from[j]);
        result.mask[j] = 1;
      }
    }
    candidate(0, 2) = sum.x / best;
    candidate(1, 2) = sum.y / best;
  } else {
    cv::Mat affine = cv::estimateAffinePartial2D(from, to, result.mask, cv::RANSAC,
                                                 options.threshold, 1000, 0.99, 10);
    if (affine.empty()) {
      result.status = "ransac_failed";
      return result;
    }
    for (int row = 0; row < 2; ++row) {
      for (int col = 0; col < 3; ++col) candidate(row, col) = affine.at<double>(row, col);
    }
  }
  result.status = "nonfinite_transform";
  for (double value : candidate.val) {
    if (!std::isfinite(value)) return result;
  }
  std::vector<cv::Point2f> support;
  double squared_error = 0;
  for (size_t i = 0; i < from.size(); ++i) {
    const auto mapped = candidate * cv::Vec3d(from[i].x, from[i].y, 1);
    const double error = std::hypot(mapped[0] - to[i].x, mapped[1] - to[i].y);
    result.mask[i] = error <= options.threshold;
    if (!result.mask[i]) continue;
    support.push_back(from[i]);
    squared_error += error * error;
  }
  result.inliers = static_cast<int>(support.size());
  result.ratio = static_cast<double>(support.size()) / from.size();
  result.status = "insufficient_inliers";
  if (result.inliers < 6 || result.ratio < 0.45) return result;
  result.residual = std::sqrt(squared_error / support.size());
  std::vector<cv::Point2f> hull;
  cv::convexHull(support, hull);
  result.coverage = cv::contourArea(hull) / size.area();
  result.status = "degenerate_support";
  if (result.coverage < 0.015) return result;
  result.status = "high_residual";
  if (result.residual > 0.8 * options.threshold) return result;
  const Pose pose = Decompose(candidate, 0);
  const cv::Vec3d center((size.width - 1) / 2., (size.height - 1) / 2., 1);
  result.status = "implausible_motion";
  if (std::abs(pose[2]) > 0.25 || std::abs(pose[3]) > 0.15 ||
      cv::norm(candidate * center - center) > 0.25 * std::hypot(size.width, size.height)) {
    return result;
  }
  result.status = "ok";
  result.matrix = candidate;
  return result;
}

Motion Tracker::Update(const cv::Mat& frame) {
  if (frame.empty() || frame.depth() != CV_8U || (frame.channels() != 1 && frame.channels() != 3) ||
      (!previous_.empty() && frame.size() != previous_.size())) {
    previous_.release();
    points_.clear();
    Motion failure;
    failure.status = "invalid_frame";
    return failure;
  }
  cv::Mat gray;
  if (frame.channels() == 3) {
    cv::cvtColor(frame, gray, cv::COLOR_BGR2GRAY);
  } else {
    gray = frame.clone();
  }
  Motion result;
  if (!previous_.empty()) {
    std::vector<cv::Point2f> forward, backward, from, to, rejected;
    std::vector<uchar> valid_forward, valid_backward;
    std::vector<float> errors;
    const auto tracking_start = Clock::now();
    double total_fb = 0;
    if (!points_.empty()) {
      cv::calcOpticalFlowPyrLK(previous_, gray, points_, forward, valid_forward, errors);
      cv::calcOpticalFlowPyrLK(gray, previous_, forward, backward, valid_backward, errors);
      for (size_t i = 0; i < points_.size(); ++i) {
        const double fb = cv::norm(points_[i] - backward[i]);
        if (valid_forward[i] && valid_backward[i] && Inside(forward[i], gray.size()) &&
            fb <= options_.fb_limit) {
          from.push_back(points_[i]);
          to.push_back(forward[i]);
          total_fb += fb;
        } else {
          rejected.push_back(points_[i]);
        }
      }
    }
    const double track_ms = Elapsed(tracking_start);
    const auto start = Clock::now();
    result = Estimate(from, to, gray.size(), options_);
    result.estimate_ms = Elapsed(start);
    result.track_ms = track_ms;
    result.fb = from.empty() ? 0 : total_fb / from.size();
    result.rejected = static_cast<int>(rejected.size());
    result.rejected_from = std::move(rejected);
    points_.clear();
    if (result.status == "ok") {
      for (size_t i = 0; i < to.size(); ++i) {
        if (result.mask[i]) points_.push_back(to[i]);
      }
    }
  }
  const auto start = Clock::now();
  cv::Mat1b available(gray.size(), uchar(255));
  const int distance = static_cast<int>(std::ceil(options_.separation));
  for (const auto& point : points_) cv::circle(available, point, distance, 0, cv::FILLED);
  constexpr int kGrid = 4;
  const int quota = (options_.features + kGrid * kGrid - 1) / (kGrid * kGrid);
  for (int gy = 0; gy < kGrid; ++gy) {
    for (int gx = 0; gx < kGrid; ++gx) {
      cv::Rect tile(gx * gray.cols / kGrid, gy * gray.rows / kGrid,
                    (gx + 1) * gray.cols / kGrid - gx * gray.cols / kGrid,
                    (gy + 1) * gray.rows / kGrid - gy * gray.rows / kGrid);
      const int occupied =
          static_cast<int>(std::count_if(points_.begin(), points_.end(), [&](const auto& p) {
            return tile.contains(cv::Point(p));
          }));
      const int slots =
          std::min(quota - occupied, options_.features - static_cast<int>(points_.size()));
      if (slots <= 0 || tile.width < 3 || tile.height < 3) continue;
      std::vector<cv::Point2f> corners;
      cv::goodFeaturesToTrack(gray(tile), corners, slots, 0.01, options_.separation,
                              available(tile));
      for (auto point : corners) {
        point += cv::Point2f(static_cast<float>(tile.x), static_cast<float>(tile.y));
        if (!available(cv::Point(point))) continue;
        points_.push_back(point);
        cv::circle(available, point, distance, 0, cv::FILLED);
        ++result.detected;
      }
    }
  }
  previous_ = std::move(gray);
  result.detect_ms = Elapsed(start);
  return result;
}

Pose Kalman::Update(const Pose& measure, double dt) {
  const cv::Vec4d scales(1, 1, 0.003, 0.003);
  const cv::Matx22d transition(1, dt, 0, 1);
  const cv::Matx22d acceleration(dt * dt * dt / 3, dt * dt / 2, dt * dt / 2, dt);
  const cv::Matx22d identity = cv::Matx22d::eye();
  Pose output;
  for (int i = 0; i < 4; ++i) {
    if (!initialized_) {
      state_[i] = {measure[i] / scales[i], 0};
      covariance_[i] = {r_, 0, 0, 100 * r_};
    } else {
      state_[i] = transition * state_[i];
      auto p = transition * covariance_[i] * transition.t() + q_ * acceleration;
      const cv::Vec2d gain(p(0, 0) / (p(0, 0) + r_), p(1, 0) / (p(0, 0) + r_));
      state_[i] += gain * (measure[i] / scales[i] - state_[i][0]);
      const auto update = identity - cv::Matx22d(gain[0], 0, gain[1], 0);
      covariance_[i] = update * p * update.t() + r_ * (gain * gain.t());
    }
    output[i] = state_[i][0] * scales[i];
  }
  initialized_ = true;
  return output;
}

std::vector<Pose> Smooth(const std::vector<Pose>& poses, const std::string& method, int radius,
                         double sigma, double dt, double q, double r) {
  if (method == "original") return poses;
  if (method != "kalman" && method != "average" && method != "gaussian") {
    throw std::invalid_argument("Unknown smoothing method");
  }
  std::vector<Pose> result;
  result.reserve(poses.size());
  Kalman filter(q, r);
  for (int i = 0; i < static_cast<int>(poses.size()); ++i) {
    if (method == "kalman") {
      result.push_back(filter.Update(poses[i], dt));
      continue;
    }
    Pose average(0, 0, 0, 0);
    double total = 0;
    const int first = std::max(0, i - radius);
    const int last = i + std::min(radius, static_cast<int>(poses.size()) - 1 - i);
    for (int j = first; j <= last; ++j) {
      const double normalized = (i - j) / sigma;
      const double weight = method == "gaussian" ? std::exp(-0.5 * normalized * normalized) : 1;
      average += weight * poses[j];
      total += weight;
    }
    result.push_back(average / total);
  }
  return result;
}

void Warp(const cv::Mat& frame, const Matrix& correction, int interpolation, cv::Mat& output,
          cv::Mat& mask) {
  const cv::Mat affine = cv::Mat(correction).rowRange(0, 2);
  cv::warpAffine(frame, output, affine, frame.size(), interpolation, cv::BORDER_CONSTANT);
  // Floating-point support counts any nonzero weight on a border pixel.
  cv::Mat weights;
  cv::warpAffine(cv::Mat1f(frame.size(), 1.f), weights, affine, frame.size(), interpolation,
                 cv::BORDER_CONSTANT);
  cv::compare(weights, 1.f, mask, cv::CMP_EQ);
}

double RequiredZoom(const Matrix& correction, cv::Size size) {
  const auto inverse = correction.inv();
  const cv::Vec3d center((size.width - 1) / 2., (size.height - 1) / 2., 1);
  const auto source_center = inverse * center;
  double zoom = 1;
  for (int axis = 0; axis < 2; ++axis) {
    const double lower = source_center[axis];
    const double upper = 2 * center[axis] - lower;
    if (lower <= 0 || upper <= 0) return std::numeric_limits<double>::infinity();
    const double reach =
        std::abs(inverse(axis, 0)) * center[0] + std::abs(inverse(axis, 1)) * center[1];
    zoom = std::max(zoom, reach / std::min(lower, upper));
  }
  return zoom;
}
}  // namespace eis
