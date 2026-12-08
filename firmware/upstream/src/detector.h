// Surge detector: median filter -> combined level -> least-squares slope -> rule.
// Python twin: cloud/kepalaair/riserate.py (checked by tests/vectors/rise_rate.json).
#pragma once
#include <stdint.h>

#include "config.h"

class SurgeDetector {
 public:
  enum Trigger : uint8_t { NONE = 0, CONFIRM_WL2 = 1, CONFIRM_OVERRIDE = 2 };

  // Feed one 100 ms sample (cm). Returns a trigger when a surge is detected.
  Trigger step(float wl1Cm, float wl2Cm);

  float levelCm() const { return level_; }
  float riseCms() const { return rise_; }
  float wl1Filtered() const { return f1_; }
  float wl2Filtered() const { return f2_; }
  static const char* name(Trigger t) { return t == CONFIRM_WL2 ? "WL2" : (t == CONFIRM_OVERRIDE ? "OVERRIDE" : ""); }

 private:
  static float median(const float* v, int n);
  static float slope(const float* ring, int head, int n, float dtS);
  float combined(float wl1, float wl2) const;

  float raw1_[MEDIAN_N] = {0}, raw2_[MEDIAN_N] = {0};
  int rawCount_ = 0, rawHead_ = 0;
  float lvl_[WINDOW_N] = {0}, wl2Win_[WINDOW_N] = {0};
  int winCount_ = 0, winHead_ = 0;  // winHead_ = index of the oldest sample once full
  int candidateLeft_ = 0;
  float level_ = 0, rise_ = 0, f1_ = 0, f2_ = 0;
};
