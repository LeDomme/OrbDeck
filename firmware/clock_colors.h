#pragma once

#include <cstdint>

namespace orbdeck {

// Outside the RGB24 range: retain the exact original per-face palette.
inline constexpr uint32_t ORIGINAL_CLOCK_COLOR = 0x01000000u;

inline constexpr uint32_t rgb24(unsigned r, unsigned g, unsigned b) {
  return (r << 16) | (g << 8) | b;
}
inline constexpr unsigned unit_channel(float value) {
  // Also reject NaN without converting it to an integer.
  return !(value > 0.0f) ? 0u : value >= 1.0f ? 255u : static_cast<unsigned>(value * 255.0f + 0.5f);
}
inline constexpr uint32_t clock_color(bool enabled, float r, float g, float b) {
  return enabled ? rgb24(unit_channel(r), unit_channel(g), unit_channel(b)) : ORIGINAL_CLOCK_COLOR;
}
inline constexpr uint32_t scale_clock_color(uint32_t rgb, unsigned percent) {
  return rgb24(((rgb >> 16) & 255u) * percent / 100u,
               ((rgb >> 8) & 255u) * percent / 100u,
               (rgb & 255u) * percent / 100u);
}
struct GlowPalette {
  uint32_t halo, glow, core, off;
};
inline constexpr GlowPalette digital_glow_palette(uint32_t color) {
  return color == ORIGINAL_CLOCK_COLOR
      ? GlowPalette{0x00302bu, 0x19b894u, 0x9affdau, 0x041211u}
      : GlowPalette{scale_clock_color(color, 19), scale_clock_color(color, 72),
                    color, scale_clock_color(color, 7)};
}
inline constexpr uint32_t digital_lit(uint32_t color) {
  return color == ORIGINAL_CLOCK_COLOR ? 0xf5f5f5u : color;
}
inline constexpr uint32_t digital_unlit(uint32_t color) {
  return color == ORIGINAL_CLOCK_COLOR ? 0x0e0e0eu : scale_clock_color(color, 6);
}

}  // namespace orbdeck
