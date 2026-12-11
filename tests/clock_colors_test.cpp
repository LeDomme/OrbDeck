#include "../firmware/clock_colors.h"
#include <cassert>
#include <limits>

using namespace orbdeck;

int main() {
  assert(clock_color(false, 1, 0, 0) == ORIGINAL_CLOCK_COLOR);
  assert(clock_color(true, 1, 0, 0) == 0xff0000u);
  assert(clock_color(true, 0, 1, 0) == 0x00ff00u);
  assert(clock_color(true, 0, 0, 1) == 0x0000ffu);
  assert(clock_color(true, 0, 0, 0) == 0u);
  assert(clock_color(true, 0.5f, -1, 2) == 0x8000ffu);
  assert(unit_channel(std::numeric_limits<float>::quiet_NaN()) == 0);
  assert(scale_clock_color(0xff8040u, 30) == 0x4c2613u);
  assert(scale_clock_color(0xff8040u, 100) == 0xff8040u);
  assert(digital_lit(ORIGINAL_CLOCK_COLOR) == 0xf5f5f5u);
  assert(digital_unlit(ORIGINAL_CLOCK_COLOR) == 0x0e0e0eu);
  assert(digital_lit(0xff0000u) == 0xff0000u);
  assert(digital_unlit(0xff0000u) == 0x0f0000u);
  const auto original = digital_glow_palette(ORIGINAL_CLOCK_COLOR);
  assert(original.halo == 0x00302bu && original.glow == 0x19b894u);
  assert(original.core == 0x9affdau && original.off == 0x041211u);
  const auto red = digital_glow_palette(0xff0000u);
  assert(red.halo == 0x300000u && red.glow == 0xb70000u);
  assert(red.core == 0xff0000u && red.off == 0x110000u);
  const auto blue = digital_glow_palette(0x0000ffu);
  assert(blue.halo == 0x000030u && blue.glow == 0x0000b7u);
  assert(blue.core == 0x0000ffu && blue.off == 0x000011u);
}
