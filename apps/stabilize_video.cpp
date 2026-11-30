#include <algorithm>
#include <chrono>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <opencv2/imgcodecs.hpp>
#include <opencv2/imgproc.hpp>
#include <opencv2/videoio.hpp>
#include <stdexcept>

#include "eis/eis.h"

namespace {
using Clock = std::chrono::steady_clock;
double Ms(Clock::time_point start) {
  return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}

struct Row {
  eis::Pose raw{};
  eis::Pose increment{};
  std::string status;
  std::string fit;
  eis::Pose candidate{};
  int forward = 0, backward = 0;
  bool reset = false;
  double feature_coverage = 0, confidence = 0;
  int detected = 0, tracked = 0, rejected = 0, inliers = 0;
  double ratio = 0, coverage = 0, residual = 0, fb = 0;
  double detect = 0, track = 0, estimate = 0, compose = 0, decode = 0;
};

void WritePose(std::ostream& out, const eis::Pose& pose) {
  for (double value : pose.val) out << ',' << value;
}

int Run(int argc, char** argv) {
  if (argc == 1 || std::string(argv[1]) == "--help") {
    std::cout << "stabilize_video --input in.avi --output out.avi --metrics frames.csv\n"
                 "  [--method original|average|gaussian|kalman] [--model translation|similarity]\n"
                 "  [--radius 10] [--sigma 4] [--q 30] [--r 9] [--zoom 1.12|safe]\n"
                 "  [--interpolation linear|nearest] [--features 360] [--separation 12]\n"
                 "  [--fb 1.25] [--threshold 2] [--threads 1] [--visualization prefix]\n"
                 "  [--benchmark yes] [--tracking baseline|wide] [--geometry global|edge]\n"
                 "  [--confidence no|yes] [--lag 0] [--matches file.csv]\n"
                 "  Extra methods: causal_average, ema, fixed_lag, adaptive_kalman\n";
    return argc == 1 ? 2 : 0;
  }
  std::map<std::string, std::string> args{{"input", ""},
                                          {"output", ""},
                                          {"metrics", ""},
                                          {"visualization", ""},
                                          {"method", "gaussian"},
                                          {"model", "similarity"},
                                          {"radius", "10"},
                                          {"sigma", "4"},
                                          {"q", "30"},
                                          {"r", "9"},
                                          {"zoom", "1.12"},
                                          {"interpolation", "linear"},
                                          {"features", "360"},
                                          {"separation", "12"},
                                          {"fb", "1.25"},
                                          {"threshold", "2"},
                                          {"threads", "1"},
                                          {"benchmark", "no"},
                                          {"tracking", "baseline"},
                                          {"geometry", "global"},
                                          {"confidence", "no"},
                                          {"lag", "0"},
                                          {"matches", ""}};
  for (int i = 1; i < argc; i += 2) {
    const std::string key(argv[i]);
    if (i + 1 == argc || key.rfind("--", 0) != 0 || !args.count(key.substr(2))) {
      throw std::invalid_argument("Expected a recognized option and value: " + key);
    }
    args[key.substr(2)] = argv[i + 1];
  }
  const auto number = [&](const std::string& key, double low, double high, bool integer = false) {
    size_t consumed = 0;
    const double value = std::stod(args[key], &consumed);
    if (consumed != args[key].size() || !std::isfinite(value) || value < low || value > high ||
        (integer && value != std::floor(value))) {
      throw std::invalid_argument("Invalid --" + key);
    }
    return value;
  };
  const auto choice = [&](const std::string& key, std::initializer_list<std::string> allowed) {
    for (const auto& option : allowed)
      if (args[key] == option) return args[key];
    throw std::invalid_argument("Invalid --" + key);
  };
  const auto method = choice("method", {"original", "average", "gaussian", "kalman",
                                        "causal_average", "ema", "fixed_lag", "adaptive_kalman"});
  const bool confidence_policy = choice("confidence", {"no", "yes"}) == "yes";
  const int lag = static_cast<int>(number("lag", 0, 10000, true));
  const bool benchmark = choice("benchmark", {"yes", "no"}) == "yes";
  const bool safe = args["zoom"] == "safe";
  double zoom = safe ? 1 : number("zoom", 1, 10);
  const int radius = static_cast<int>(number("radius", 0, 10000, true));
  const double sigma = number("sigma", 0.01, 10000);
  const double q = number("q", 0, 1e9), r = number("r", 1e-9, 1e9);
  const int interpolation = choice("interpolation", {"nearest", "linear"}) == "nearest"
                                ? cv::INTER_NEAREST
                                : cv::INTER_LINEAR;
  eis::Options options;
  options.translation = choice("model", {"translation", "similarity"}) == "translation";
  options.features = static_cast<int>(number("features", 6, 5000, true));
  options.separation = number("separation", 1, 1000);
  options.fb_limit = number("fb", 0.01, 100);
  options.threshold = number("threshold", 0.01, 100);
  options.edges = choice("geometry", {"global", "edge"}) == "edge";
  if (choice("tracking", {"baseline", "wide"}) == "wide") {
    options.lk_window = 31;
    options.lk_depth = 4;
    options.fresh = true;
  }
  cv::setNumThreads(static_cast<int>(number("threads", 1, 64, true)));
  cv::setRNGSeed(42);
  if (args["input"].empty() || args["metrics"].empty() || (!benchmark && args["output"].empty())) {
    throw std::invalid_argument(
        "Input and metrics paths are required, plus output outside benchmark mode");
  }
  namespace fs = std::filesystem;
  std::vector<fs::path> paths{fs::u8path(args["input"]), fs::u8path(args["metrics"])};
  if (!benchmark) paths.push_back(fs::u8path(args["output"]));
  if (!args["matches"].empty()) paths.push_back(fs::u8path(args["matches"]));
  if (!args["visualization"].empty()) {
    paths.push_back(fs::u8path(args["visualization"] + "_tracks.png"));
    paths.push_back(fs::u8path(args["visualization"] + "_failure.png"));
  }
  for (size_t i = 0; i < paths.size(); ++i) {
    for (size_t j = 0; j < i; ++j) {
      if (fs::weakly_canonical(paths[i]) == fs::weakly_canonical(paths[j]) ||
          (fs::exists(paths[i]) && fs::exists(paths[j]) && fs::equivalent(paths[i], paths[j]))) {
        throw std::invalid_argument("Input, video, metrics and visualization paths must differ");
      }
    }
  }
  cv::VideoCapture input(args["input"]);
  const double fps = input.get(cv::CAP_PROP_FPS);
  if (!input.isOpened() || !std::isfinite(fps) || fps <= 0) {
    throw std::runtime_error("Cannot open input with a valid frame rate");
  }
  eis::Tracker tracker(options);
  std::ofstream matches;
  if (!args["matches"].empty()) {
    matches.open(args["matches"]);
    if (!matches) throw std::runtime_error("Cannot write correspondences");
    matches << "frame,x,y,u,v\n";
  }
  std::vector<Row> rows;
  std::vector<eis::Pose> raw;
  eis::Matrix accumulated = eis::Matrix::eye();
  cv::Mat frame, previous, best_visualization, failure_visualization;
  size_t most_outliers = 0;
  cv::Size size;
  for (;;) {
    const auto decode = Clock::now();
    if (!input.read(frame)) break;
    Row row;
    row.decode = Ms(decode);
    if (rows.empty()) size = frame.size();
    if (frame.size() != size) throw std::runtime_error("Frame size changed");
    const auto update = tracker.Update(frame);
    const auto compose = Clock::now();
    accumulated = update.matrix * accumulated;
    row.raw = eis::Decompose(accumulated, raw.empty() ? 0 : raw.back()[2]);
    row.increment = eis::Decompose(update.matrix, 0);
    row.compose = Ms(compose);
    row.status = update.status;
    row.fit = update.fit;
    row.candidate = update.candidate;
    row.forward = update.forward;
    row.backward = update.backward;
    row.reset = update.reset;
    row.feature_coverage = update.feature_coverage;
    row.confidence = eis::Confidence(update);
    row.detected = update.detected;
    row.tracked = static_cast<int>(update.from.size());
    row.rejected = update.rejected;
    row.inliers = update.inliers;
    row.ratio = update.ratio;
    row.coverage = update.coverage;
    row.residual = update.residual;
    row.fb = update.fb;
    row.detect = update.detect_ms;
    row.track = update.track_ms;
    row.estimate = update.estimate_ms;
    if (matches.is_open()) {
      for (size_t j = 0; j < update.from.size(); ++j) {
        matches << rows.size() << ',' << update.from[j].x << ',' << update.from[j].y << ','
                << update.to[j].x << ',' << update.to[j].y << '\n';
      }
    }
    rows.push_back(row);
    raw.push_back(row.raw);
    if (!args["visualization"].empty()) {
      const size_t outliers =
          update.rejected_from.size() +
          static_cast<size_t>(std::count(update.mask.begin(), update.mask.end(), 0));
      const bool accepted = update.status == "ok";
      if (!previous.empty() &&
          ((accepted && (best_visualization.empty() || outliers > most_outliers)) ||
           (!accepted && failure_visualization.empty()))) {
        if (accepted) most_outliers = outliers;
        cv::Mat& picture = accepted ? best_visualization : failure_visualization;
        picture = previous.clone();
        for (size_t i = 0; i < update.from.size(); ++i) {
          const cv::Scalar color = i < update.mask.size() && update.mask[i]
                                       ? cv::Scalar(65, 220, 65)
                                       : cv::Scalar(25, 80, 255);
          cv::circle(picture, update.from[i], 2, color, 1, cv::LINE_AA);
          cv::arrowedLine(picture, update.from[i], update.to[i], color, 1, cv::LINE_AA);
        }
        for (auto point : update.rejected_from) {
          cv::drawMarker(picture, point, cv::Scalar(0, 175, 255), cv::MARKER_TILTED_CROSS, 7);
        }
        cv::putText(picture, std::to_string(rows.size() - 1) + " " + update.status, {10, 24},
                    cv::FONT_HERSHEY_SIMPLEX, .6, cv::Scalar(255, 255, 255), 2);
      }
      previous = frame.clone();
    }
  }
  if (rows.empty()) throw std::runtime_error("Input contains no decodable frames");
  if (matches.is_open()) {
    matches.flush();
    if (!matches) throw std::runtime_error("Writing correspondences failed");
  }
  input.release();
  if (!best_visualization.empty() &&
      !cv::imwrite(args["visualization"] + "_tracks.png", best_visualization)) {
    throw std::runtime_error("Cannot write visualization");
  }
  if (!failure_visualization.empty() &&
      !cv::imwrite(args["visualization"] + "_failure.png", failure_visualization)) {
    throw std::runtime_error("Cannot write failure visualization");
  }

  const auto smoothing = Clock::now();
  std::vector<double> confidence;
  for (const auto& row : rows) confidence.push_back(row.confidence);
  const auto target = eis::Smooth(raw, method, radius, sigma, 1 / fps, q, r, lag, confidence);
  const double smoothing_ms = Ms(smoothing);
  std::vector<eis::Matrix> corrections;
  std::vector<double> required;
  std::vector<double> border_ms;
  std::vector<double> correction_gains;
  double recovery = 1;
  for (size_t i = 0; i < rows.size(); ++i) {
    const auto start = Clock::now();
    corrections.push_back(method == "original"
                              ? eis::Matrix::eye()
                              : eis::Correction(eis::Compose(raw[i]), eis::Compose(target[i])));
    recovery = confidence[i] == 0 ? 0 : std::min(1., recovery + .2);
    const double gain = confidence_policy ? recovery * confidence[i] : 1;
    corrections.back() = eis::ScaleCorrection(corrections.back(), gain, size);
    correction_gains.push_back(gain);
    required.push_back(eis::RequiredZoom(corrections.back(), size));
    if (safe) zoom = std::max(zoom, required.back());
    border_ms.push_back(Ms(start));
  }
  if (!std::isfinite(zoom) || zoom > 10) {
    throw std::runtime_error("Sequence has no practical centered safe crop");
  }
  input.open(args["input"]);
  cv::VideoWriter writer;
  if (!benchmark &&
      !writer.open(args["output"], cv::VideoWriter::fourcc('M', 'J', 'P', 'G'), fps, size)) {
    throw std::runtime_error("Cannot open output video");
  }
  std::ofstream metrics(args["metrics"]);
  if (!metrics) throw std::runtime_error("Cannot open metrics file");
  metrics << std::setprecision(12)
          << "frame,time,status,detected,tracked,rejected,inliers,inlier_ratio,coverage,residual,fb"
             ",dx,dy,dtheta,dlog_scale,x,y,theta,log_scale,target_x,target_y,target_theta,target_"
             "log_scale"
             ",correction_x,correction_y,correction_theta,correction_log_scale"
             ",zoom,required_zoom,retained_area,invalid_area,lookahead_frames,crop_lookahead_frames"
             ",detect_ms,track_ms,estimate_ms,compose_ms,smooth_ms,border_ms,warp_ms,decode_ms,"
             "encode_ms,forward_valid,backward_valid,feature_coverage,model_valid,rejection_reason,"
             "fallback_reason,reinitialized,fit,confidence,correction_gain,correction_center_px,"
             "candidate_dx,candidate_dy,candidate_theta,candidate_log_scale\n";
  const auto zoom_matrix = eis::Zoom(size, zoom);
  const int future = method == "fixed_lag"                         ? lag
                     : method == "average" || method == "gaussian" ? radius
                                                                   : 0;
  const auto lookahead = std::min<size_t>(future, rows.size() - 1);
  const size_t crop_lookahead = safe ? rows.size() - 1 : 0;
  for (size_t i = 0; i < rows.size(); ++i) {
    const auto decode = Clock::now();
    if (!input.read(frame)) throw std::runtime_error("Second pass ended early");
    const double decode_ms = Ms(decode);
    const auto warp = Clock::now();
    cv::Mat output, mask;
    eis::Warp(frame, zoom_matrix * corrections[i], interpolation, output, mask);
    const double warp_ms = Ms(warp);
    const auto border = Clock::now();
    const double invalid = 1 - static_cast<double>(cv::countNonZero(mask)) / size.area();
    const double border_total = border_ms[i] + Ms(border);
    const auto encode = Clock::now();
    if (writer.isOpened()) writer.write(output);
    const double encode_ms = writer.isOpened() ? Ms(encode) : 0;
    const auto& row = rows[i];
    metrics << i << ',' << i / fps << ',' << row.status << ',' << row.detected << ',' << row.tracked
            << ',' << row.rejected << ',' << row.inliers << ',' << row.ratio << ',' << row.coverage
            << ',' << row.residual << ',' << row.fb;
    WritePose(metrics, row.increment);
    WritePose(metrics, row.raw);
    WritePose(metrics, target[i]);
    WritePose(metrics, eis::Decompose(corrections[i], 0));
    metrics << ',' << zoom << ',' << required[i] << ',' << 1 / (zoom * zoom) << ',' << invalid
            << ',' << lookahead << ',' << crop_lookahead << ',' << row.detect << ',' << row.track
            << ',' << row.estimate << ',' << row.compose << ',' << smoothing_ms / rows.size() << ','
            << border_total << ',' << warp_ms << ',' << row.decode + decode_ms << ',' << encode_ms
            << ',' << row.forward << ',' << row.backward << ',' << row.feature_coverage << ','
            << (row.status == "ok") << ',' << (row.reset ? row.status : "") << ','
            << (row.reset ? "hold_pose_" + row.status : "") << ',' << row.reset << ',' << row.fit
            << ',' << row.confidence << ',' << correction_gains[i];
    const cv::Vec3d center((size.width - 1) / 2., (size.height - 1) / 2., 1);
    metrics << ',' << cv::norm(corrections[i] * center - center);
    WritePose(metrics, row.candidate);
    metrics << '\n';
  }
  metrics.flush();
  if (!metrics) throw std::runtime_error("Writing metrics failed");
  std::cout << rows.size() << " frames, " << fps << " FPS source, " << lookahead
            << " smoothing look-ahead frames, " << crop_lookahead
            << " crop look-ahead frames, OpenCV " << CV_VERSION << '\n';
  return 0;
}
}  // namespace

int main(int argc, char** argv) {
  try {
    return Run(argc, argv);
  } catch (const std::exception& error) {
    std::cerr << "stabilize_video: " << error.what() << '\n';
    return 1;
  }
}
