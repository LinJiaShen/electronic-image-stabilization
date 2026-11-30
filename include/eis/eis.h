#ifndef EIS_EIS_H_
#define EIS_EIS_H_

#include <opencv2/core.hpp>
#include <string>
#include <vector>

namespace eis {
using Matrix = cv::Matx33d;
using Pose = cv::Vec4d;

struct Options {
  int features = 360;
  double separation = 12;
  double fb_limit = 1.25;
  bool translation = false;
  double threshold = 2;
  int lk_window = 21;
  int lk_depth = 3;
  bool fresh = false;
  bool edges = false;
};

struct Motion {
  Matrix matrix = Matrix::eye();
  std::string status = "initial";
  int detected = 0;
  int rejected = 0;
  int inliers = 0;
  int forward = 0, backward = 0;
  bool reset = false;
  std::string fit = "global";
  Pose candidate{};
  double feature_coverage = 0;
  double ratio = 0;
  double coverage = 0;
  double residual = 0;
  double fb = 0;
  double detect_ms = 0;
  double track_ms = 0;
  double estimate_ms = 0;
  std::vector<cv::Point2f> from, to, rejected_from;
  std::vector<uchar> mask;
};

Matrix Compose(const Pose& p);
Pose Decompose(const Matrix& m, double last_angle);
Matrix Correction(const Matrix& raw, const Matrix& target);
Matrix Zoom(cv::Size size, double zoom);
Motion Estimate(const std::vector<cv::Point2f>& from, const std::vector<cv::Point2f>& to,
                cv::Size size, const Options& options);
double Confidence(const Motion& motion);
Matrix ScaleCorrection(const Matrix& correction, double gain, cv::Size size);
class Tracker {
 public:
  explicit Tracker(Options options) : options_(options) {}
  Motion Update(const cv::Mat& frame);

 private:
  Options options_;
  cv::Mat previous_;
  std::vector<cv::Point2f> points_;
};

class Kalman {
 public:
  Kalman(double q, double r) : q_(q), r_(r) {}
  Pose Update(const Pose& measure, double dt, double variance_factor = 1);

 private:
  double q_, r_;
  bool initialized_ = false;
  cv::Vec2d state_[4]{};
  cv::Matx22d covariance_[4]{};
};

std::vector<Pose> Smooth(const std::vector<Pose>& poses, const std::string& method, int radius,
                         double sigma, double dt, double q, double r, int lag = 0,
                         const std::vector<double>& confidence = {});
void Warp(const cv::Mat& frame, const Matrix& correction, int interpolation, cv::Mat& output,
          cv::Mat& mask);
double RequiredZoom(const Matrix& correction, cv::Size size);
}  // namespace eis
#endif
