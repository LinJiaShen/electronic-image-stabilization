#include <cmath>
#include <iostream>
#include <limits>
#include <opencv2/imgproc.hpp>
#include <stdexcept>

#include "eis/eis.h"

namespace {
void Check(bool value, const char* message) {
  if (!value) throw std::runtime_error(message);
}
void Near(double actual, double expected, double tolerance = 1e-8) {
  if (!(std::abs(actual - expected) < tolerance)) {
    std::cerr << "actual " << actual << ", expected " << expected << '\n';
    throw std::runtime_error("Numeric comparison failed");
  }
}
void Geometry() {
  const auto rotate = eis::Compose({0, 0, CV_PI / 2, 0});
  const auto translate = eis::Compose({4, -3, 0, 0});
  const auto scale = eis::Compose({0, 0, 0, std::log(2.)});
  const cv::Vec3d point(2, 1, 1);
  const auto p = translate * rotate * scale * point;
  Near(p[0], 2);
  Near(p[1], 1);
  const auto raw = translate * rotate * scale;
  Near(cv::norm(raw.inv() * p - point), 0);
  Near(cv::norm(eis::Correction(raw, translate) * p - cv::Vec3d(6, -2, 1)), 0);
  Near(cv::norm(eis::Correction(raw, raw) - eis::Matrix::eye()), 0);
  Near(eis::Decompose(eis::Compose({0, 0, -3.1, 0}), 3.1)[2], 2 * CV_PI - 3.1);
}
void Estimation() {
  std::vector<cv::Point2f> a, b;
  for (int y : {20, 60, 120}) {
    for (int x : {20, 60, 120, 180}) {
      a.emplace_back(static_cast<float>(x), static_cast<float>(y));
      b.emplace_back(1.02f * x - .07f * y + 4, .07f * x + 1.02f * y - 3);
    }
  }
  b.back() = {4, 190};
  auto fit = eis::Estimate(a, b, {200, 200}, {});
  Check(fit.status == "ok" && fit.inliers == 11 && fit.mask.back() == 0, "RANSAC");
  Near(fit.matrix(0, 0), 1.02, 1e-5);
  Near(fit.matrix(1, 0), .07, 1e-5);
  Near(fit.matrix(0, 2), 4, 1e-4);
  for (size_t i = 0; i < a.size(); ++i) b[i] = a[i] + cv::Point2f(5, -2);
  eis::Options translation;
  translation.translation = true;
  fit = eis::Estimate(a, b, {200, 200}, translation);
  Check(fit.status == "ok", "Translation status");
  Near(fit.matrix(0, 2), 5);
  Near(fit.matrix(1, 2), -2);
  Check(eis::Estimate(a, b, {0, 200}, translation).status == "invalid_geometry",
        "Empty geometry must fail");
  b[0].x = std::numeric_limits<float>::quiet_NaN();
  Check(eis::Estimate(a, b, {200, 200}, translation).status == "invalid_geometry",
        "Nonfinite correspondence must fail");
  a.assign(12, {20, 20});
  b.assign(12, {25, 18});
  Check(eis::Estimate(a, b, {200, 200}, translation).status == "degenerate_support",
        "Repeated points must fail");
}
void Smoothing() {
  std::vector<eis::Pose> p{{0, 0, 0, 0}, {6, 0, 0, 0}, {0, 0, 0, 0}};
  Near(eis::Smooth(p, "average", 1, 1, 1, 1, 1)[0][0], 3);
  Near(eis::Smooth(p, "average", 1, 1, 1, 1, 1)[1][0], 2);
  Near(eis::Smooth(p, "gaussian", 1, 1, 1, 1, 1)[1][0], 6 / (1 + 2 * std::exp(-.5)));
  const auto full = eis::Smooth(p, "kalman", 1, 1, 1, 0, 1);
  p.pop_back();
  const auto prefix = eis::Smooth(p, "kalman", 1, 1, 1, 0, 1);
  Near(full[1][0], 6 * 101. / 102.);
  Near(full[1][0], prefix[1][0]);
  p.emplace_back(90, 0, 0, 0);
  for (const auto* method : {"causal_average", "ema", "adaptive_kalman"}) {
    p.back()[0] = 90;
    const auto before = eis::Smooth(p, method, 2, 1, 1, 1, 1, 0, {1, 1, 1});
    p.back()[0] = 999;
    const auto after = eis::Smooth(p, method, 2, 1, 1, 1, 1, 0, {1, 1, 1});
    Near(before[1][0], after[1][0]);
  }
  const auto lag = eis::Smooth(p, "fixed_lag", 2, 1, 1, 1, 1, 1);
  Near(lag[0][0], 6 * std::exp(-.5) / (1 + std::exp(-.5)));
  const auto shift = eis::Compose({6, -4, 0, 0});
  Near(cv::norm(eis::ScaleCorrection(shift, 0, {640, 480}) - eis::Matrix::eye()), 0);
  Near(eis::ScaleCorrection(shift, .5, {640, 480})(0, 2), 3);
}
void EdgeConsensus() {
  std::vector<cv::Point2f> a, b;
  for (float y : {10.f, 50.f, 150.f, 190.f}) {
    for (float x : {10.f, 30.f, 170.f, 190.f, 180.f}) {
      a.emplace_back(x, y);
      b.emplace_back(x + 2, y);
    }
  }
  for (float y = 45; y < 155; y += 11) {
    for (float x = 45; x < 155; x += 11) {
      a.emplace_back(x, y);
      b.emplace_back(x + 12, y);
    }
  }
  Near(eis::Estimate(a, b, {200, 200}, {}).matrix(0, 2), 12, 1e-5);
  eis::Options options;
  options.edges = true;
  const auto fit = eis::Estimate(a, b, {200, 200}, options);
  Check(fit.fit == "edge" && fit.status == "ok", "Distributed edge consensus");
  Near(fit.matrix(0, 2), 2, 1e-5);
  Check(eis::Confidence(fit) > .9, "Clean edge confidence");
  eis::Motion rejected;
  rejected.status = "insufficient_inliers";
  Near(eis::Confidence(rejected), 0);
}
void Image() {
  cv::Mat1b image(100, 100, uchar(0));
  image(10, 15) = 255;
  const auto shift = eis::Compose({4, -3, 0, 0});
  cv::Mat out, mask;
  eis::Warp(image, shift, cv::INTER_NEAREST, out, mask);
  Check(out.at<uchar>(7, 19) == 255 && cv::countNonZero(mask) == 96 * 97, "Warp and mask");
  eis::Warp(image, eis::Compose({.5, 0, 0, 0}), cv::INTER_LINEAR, out, mask);
  Check(out.at<uchar>(10, 15) == 128 && !mask.at<uchar>(10, 0), "Bilinear support");
  Near(eis::RequiredZoom(shift, image.size()), 49.5 / 45.5);
  cv::RNG random(4);
  random.fill(image, cv::RNG::UNIFORM, 0, 256);
  eis::Tracker tracker({});
  Check(tracker.Update(cv::Mat()).status == "invalid_frame", "Invalid input");
  Check(tracker.Update(image).status == "initial", "Initial frame");
  cv::Mat1b blank(image.size(), uchar(128));
  Check(tracker.Update(blank).status != "ok", "Flat-frame failure");
  tracker.Update(image);
  Check(tracker.Update(image).status == "ok", "Tracking recovers");
}
}  // namespace

int main() {
  try {
    cv::setNumThreads(1);
    Geometry();
    Estimation();
    EdgeConsensus();
    Smoothing();
    Image();
  } catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
  }
}
