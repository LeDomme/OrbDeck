#pragma once

#include <cstdint>
#include <cstddef>

namespace orbdeck {

// Quarter-wave integer lookup; no floating-point trigonometry, heap or artwork.
// Angles use half-degrees (720 units per revolution), clockwise from 12.
inline constexpr int16_t ANALOG_SIN_QUARTER[] = {
    0, 18, 36, 54, 71, 89, 107, 125, 143, 160, 178, 195, 213,
    230, 248, 265, 282, 299, 316, 333, 350, 367, 384, 400, 416, 433,
    449, 465, 481, 496, 512, 527, 543, 558, 573, 587, 602, 616, 630,
    644, 658, 672, 685, 698, 711, 724, 737, 749, 761, 773, 784, 796,
    807, 818, 828, 839, 849, 859, 868, 878, 887, 896, 904, 912, 920,
    928, 935, 943, 949, 956, 962, 968, 974, 979, 984, 989, 994, 998,
    1002, 1005, 1008, 1011, 1014, 1016, 1018, 1020, 1022, 1023, 1023, 1024, 1024
};

inline constexpr int analog_sin(int half_degrees) {
  int angle = half_degrees % 720;
  if (angle < 0) angle += 720;
  const bool negative = angle >= 360;
  if (negative) angle -= 360;
  if (angle > 180) angle = 360 - angle;
  const int index = angle / 2;
  int value = ANALOG_SIN_QUARTER[index];
  if (angle % 2) value = (value + ANALOG_SIN_QUARTER[index+1] + 1) / 2;
  return negative ? -value : value;
}

struct AnalogPoint { int x, y; };

inline constexpr int analog_scaled(int value, int radius) {
  const int product = value * radius;
  return (product + (product < 0 ? -512 : 512)) / 1024;
}

inline constexpr AnalogPoint analog_point(int angle, int radius) {
  return {120 + analog_scaled(analog_sin(angle), radius),
          120 - analog_scaled(analog_sin(angle + 180), radius)};
}

inline constexpr int analog_time(bool valid, int hour, int minute, int second) {
  return valid && hour >= 0 && hour < 24 && minute >= 0 && minute < 60 &&
      second >= 0 && second < 60 ? hour*3600 + minute*60 + second : -1;
}

struct AnalogHands {
  int hour, minute, second;
};

inline constexpr AnalogHands analog_hands(int time) {
  // Hour advances by half a degree per minute; minute advances by
  // half a degree every five seconds. Seconds tick once per second.
  return time >= 0 && time < 86400
      ? AnalogHands{(time / 60) % 720, (time / 5) % 720, (time % 60) * 12}
      : AnalogHands{-1,-1,-1};
}

// Wire value is a signed UTC offset in seconds. No allocation or libc parsing.
template<typename String>
inline constexpr bool parse_analog_offset(const String &value, int &offset) {
  if (value.size() < 1 || value.size() > 6) return false;
  size_t i = 0;
  bool negative = value[0] == '-';
  if (negative || value[0] == '+') ++i;
  if (i == value.size()) return false;
  int result = 0;
  for (; i < value.size(); ++i) {
    if (value[i] < '0' || value[i] > '9') return false;
    result = result * 10 + value[i] - '0';
    if (result > 86400) return false;
  }
  offset = negative ? -result : result;
  return true;
}
inline constexpr int analog_local_time(int utc_seconds, int offset, bool seconds) {
  if (utc_seconds < 0 || utc_seconds >= 86400 || offset < -86400 || offset > 86400) return -1;
  int local = (utc_seconds + offset + 86400) % 86400;
  return seconds ? local : local / 60 * 60;
}

}  // namespace orbdeck
