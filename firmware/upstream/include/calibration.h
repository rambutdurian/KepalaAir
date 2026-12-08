// ADC millivolts -> water depth (cm) lookup tables, one per strip.
// PLACEHOLDER VALUES: replace them with your own measurements (docs/calibration.md).
// Each row: { raw_mV, depth_cm } in increasing raw_mV order.
#pragma once

struct CalPoint { float mv; float cm; };

static const CalPoint CAL_WL1[] = {
  {   0, 0.0f }, { 400, 0.5f }, { 900, 1.0f }, { 1250, 1.5f }, { 1500, 2.0f },
  { 1700, 2.5f }, { 1850, 3.0f }, { 1980, 3.5f }, { 2080, 4.0f },
};
static const CalPoint CAL_WL2[] = {
  {   0, 0.0f }, { 400, 0.5f }, { 900, 1.0f }, { 1250, 1.5f }, { 1500, 2.0f },
  { 1700, 2.5f }, { 1850, 3.0f }, { 1980, 3.5f }, { 2080, 4.0f },
};

// Raindrop module: dry plate reads HIGH (near supply), wet plate reads LOW.
#define RAIN_DRY_MV 3000
#define RAIN_WET_MV 900

template <size_t N>
inline float calLookup(const CalPoint (&t)[N], float mv) {
  if (mv <= t[0].mv) return t[0].cm;
  for (size_t i = 1; i < N; i++) {
    if (mv <= t[i].mv) {
      float span = t[i].mv - t[i - 1].mv;
      return span > 0 ? t[i - 1].cm + (t[i].cm - t[i - 1].cm) * (mv - t[i - 1].mv) / span : t[i].cm;
    }
  }
  return t[N - 1].cm;
}
