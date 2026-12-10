#include "../firmware/night_mode.h"
#include <cassert>
#include <limits>

using namespace orbdeck;

int main() {
  constexpr int start = seconds_of_day(22, 0, 0);
  constexpr int end = seconds_of_day(7, 0, 0);
  assert(seconds_of_day(23, 59, 59) == 86399);
  assert(seconds_of_day(24, 0, 0) == -1);
  assert(seconds_of_day(0, 60, 0) == -1);
  assert(seconds_of_day(0, 0, 60) == -1);
  assert(!night_mode_active(true, true, start - 1, start, end));
  assert(night_mode_active(true, true, start, start, end));
  assert(night_mode_active(true, true, 86399, start, end));
  assert(night_mode_active(true, true, 0, start, end));
  assert(night_mode_active(true, true, end - 1, start, end));
  assert(!night_mode_active(true, true, end, start, end));
  assert(!night_mode_active(false, true, start, start, end));
  assert(!night_mode_active(true, false, start, start, end));
  assert(!night_mode_active(true, true, start, start, start));
  assert(!night_mode_active(true, true, -1, start, end));
  assert(!night_mode_active(true, true, start, -1, end));
  assert(!night_mode_active(true, true, start, start, 86400));
  assert(night_mode_active(true, true, end, end, start));
  assert(!night_mode_active(true, true, start, end, start));
  assert(!night_mode_active(true, true, 0, end, start));
  assert(night_mode_active(true, true, 10, 10, 11));
  assert(!night_mode_active(true, true, 11, 10, 11));
  assert(effective_brightness(90, 10, false) == 90);
  assert(effective_brightness(90, 10, true) == 10);
  assert(effective_brightness(90, 1, true) == 1);
  assert(effective_brightness(10, 50, true) == 10);
  assert(effective_brightness(70, 10, true) == 10);
  assert(effective_brightness(70, 10, false) == 70);
  assert(effective_brightness(-5, 0, true) == 1);
  assert(effective_brightness(200, 200, true) == 100);
  const float nan = std::numeric_limits<float>::quiet_NaN();
  assert(effective_brightness(nan, nan, false) == 100);
  assert(effective_brightness(nan, nan, true) == 30);
  assert(effective_brightness(100, 30, true) == 30);
  assert(effective_brightness(20, nan, true) == 20);
}
