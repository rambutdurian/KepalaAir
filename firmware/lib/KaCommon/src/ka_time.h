// Wall-clock helpers: NTP (UTC) with a "synced" flag so unsynchronised runs can be excluded from latency results.
#pragma once
#include <Arduino.h>
#include <esp_timer.h>
#include <sys/time.h>
#include <time.h>

namespace ka {

// UTC milliseconds since epoch (0-based garbage until the clock is set).
inline int64_t utcMs() {
  struct timeval tv;
  gettimeofday(&tv, nullptr);
  return (int64_t)tv.tv_sec * 1000LL + tv.tv_usec / 1000;
}

// true once the clock holds a plausible date (after 2025-01-01)
inline bool clockValid() { return time(nullptr) > 1735689600; }

// Start SNTP and wait up to timeoutMs for the first sync. Returns true if synced.
bool startNtp(uint32_t timeoutMs = 10000);

// true if the last time source was NTP (false if we only have the RTC / nothing)
bool ntpSynced();
void setNtpSynced(bool v);

// Monotonic microseconds (never jumps, use for lead-time measurement)
inline int64_t monoUs() { return esp_timer_get_time(); }

}  // namespace ka
