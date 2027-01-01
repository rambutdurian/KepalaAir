// ADC millivolts -> water depth (cm) lookup tables, one per strip.
// Provisional table from the bench dips on 1 Jan 2027, both strips in tap water.
// Still to measure again: WL1 at 3 cm (estimated here, halfway between 2 and 4 cm) and the
// true depth of the last row (strips fully dipped, taken as 4 cm). See docs/calibration.md.
// Each row: { raw_mV, depth_cm } in increasing raw_mV order.
#pragma once

struct CalPoint { float mv; float cm; };

static const CalPoint CAL_WL1[] = {
  { 45, 0.0f }, { 900, 1.0f }, { 1095, 2.0f }, { 1240, 3.0f }, { 1385, 4.0f },
};
static const CalPoint CAL_WL2[] = {
  { 45, 0.0f }, { 1265, 1.0f }, { 1355, 2.0f }, { 1475, 3.0f }, { 1583, 4.0f },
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
