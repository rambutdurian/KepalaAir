#include "detector.h"

#include <math.h>
#include <string.h>

static const float DT_S = SAMPLE_PERIOD_MS / 1000.0f;

float SurgeDetector::median(const float* v, int n) {
  float s[MEDIAN_N];
  memcpy(s, v, sizeof(float) * n);
  for (int i = 1; i < n; i++) {  // insertion sort, n <= 5
    float x = s[i];
    int j = i - 1;
    while (j >= 0 && s[j] > x) { s[j + 1] = s[j]; j--; }
    s[j + 1] = x;
  }
  return (n % 2) ? s[n / 2] : 0.5f * (s[n / 2 - 1] + s[n / 2]);
}

// Least-squares slope of the n samples in a ring buffer, oldest at `head`, in units per second.
float SurgeDetector::slope(const float* ring, int head, int n, float dtS) {
  if (n < 2) return 0;
  float meanX = (n - 1) / 2.0f, meanY = 0;
  for (int i = 0; i < n; i++) meanY += ring[(head + i) % n];
  meanY /= n;
  float num = 0, den = 0;
  for (int i = 0; i < n; i++) {
    float dx = i - meanX;
    num += dx * (ring[(head + i) % n] - meanY);
    den += dx * dx;
  }
  return (num / den) / dtS;
}

float SurgeDetector::combined(float wl1, float wl2) const {
  // Water reaches WL2 only after WL1 is nearly covered, so a wet WL2 above a shallow WL1 is a splash
  // or a wiring fault (reported as WL_ORDER) and is ignored. WL2 is added on top of WL1 instead of
  // replacing it, so the level has no step if WL1 reads low when the water reaches WL2.
  if (wl2 < WL_WET_CM || wl1 < WL1_MIN_FOR_WL2_CM) return wl1;
  return fmaxf(wl1, fminf(wl1, WL2_OFFSET_CM) + wl2);
}

SurgeDetector::Trigger SurgeDetector::step(float wl1Cm, float wl2Cm) {
  // median filter over the last MEDIAN_N raw samples (fewer while starting up)
  raw1_[rawHead_] = wl1Cm;
  raw2_[rawHead_] = wl2Cm;
  rawHead_ = (rawHead_ + 1) % MEDIAN_N;
  if (rawCount_ < MEDIAN_N) rawCount_++;
  float tmp1[MEDIAN_N], tmp2[MEDIAN_N];
  for (int i = 0; i < rawCount_; i++) {  // copy oldest..newest (order does not matter for a median)
    tmp1[i] = raw1_[i];
    tmp2[i] = raw2_[i];
  }
  f1_ = median(tmp1, rawCount_);
  f2_ = median(tmp2, rawCount_);
  level_ = combined(f1_, f2_);

  // slope window
  if (winCount_ < WINDOW_N) {
    lvl_[winCount_] = level_;
    wl2Win_[winCount_] = f2_;
    winCount_++;
    if (winCount_ < WINDOW_N) return NONE;
    winHead_ = 0;
  } else {
    lvl_[winHead_] = level_;  // overwrite oldest
    wl2Win_[winHead_] = f2_;
    winHead_ = (winHead_ + 1) % WINDOW_N;
  }
  rise_ = slope(lvl_, winHead_, WINDOW_N, DT_S);
  float oldest = lvl_[winHead_];
  float newest = lvl_[(winHead_ + WINDOW_N - 1) % WINDOW_N];
  float delta = newest - oldest;
  bool wl2Rising = slope(wl2Win_, winHead_, WINDOW_N, DT_S) >= R_CONFIRM_CMS || f1_ >= WL1_FULL_CM;

  bool fast = rise_ >= R_EVAC_CMS && delta >= DELTA_MIN_CM;
  if (fast && rise_ >= OVERRIDE_FACTOR * R_EVAC_CMS) {
    candidateLeft_ = 0;
    return CONFIRM_OVERRIDE;
  }
  if (fast && candidateLeft_ == 0) candidateLeft_ = CONFIRM_WINDOW_MS / SAMPLE_PERIOD_MS;
  if (candidateLeft_ > 0) {
    if (wl2Rising) {
      candidateLeft_ = 0;
      return CONFIRM_WL2;
    }
    candidateLeft_--;
  }
  return NONE;
}
