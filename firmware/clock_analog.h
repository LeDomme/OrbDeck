#pragma once

#include <cstdint>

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

inline constexpr bool analog_center_changed(int previous, int next, int slot) {
  return slot == 2 && previous != next;
}

}  // namespace orbdeck
