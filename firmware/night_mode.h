#pragma once

#include <cmath>

namespace orbdeck {

inline constexpr int seconds_of_day(int hour, int minute, int second) {
  return hour >= 0 && hour < 24 && minute >= 0 && minute < 60 && second >= 0 && second < 60
      ? hour * 3600 + minute * 60 + second : -1;
}

// Start inclusive, end exclusive. Equal endpoints disable the schedule.
inline constexpr bool night_mode_active(bool enabled, bool time_valid, int now, int start, int end) {
  if (!enabled || !time_valid || now < 0 || now >= 86400 ||
      start < 0 || start >= 86400 || end < 0 || end >= 86400 || start == end)
    return false;
  return start < end ? now >= start && now < end : now >= start || now < end;
}

inline int clamp_brightness(float value, int minimum, int fallback) {
  if (!std::isfinite(value)) return fallback;
  if (value <= minimum) return minimum;
  if (value >= 100) return 100;
  return static_cast<int>(value);
}

inline int effective_brightness(float normal, float night, bool active) {
  const int day = clamp_brightness(normal, 10, 100);
  const int limit = clamp_brightness(night, 1, 10);
  return active && limit < day ? limit : day;
}

}  // namespace orbdeck
