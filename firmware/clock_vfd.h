#pragma once
#include <cstdint>

namespace orbdeck {

// A-G clockwise, then the center segment. Original procedural geometry.
inline constexpr uint8_t vfd_mask(int digit, bool dash = false) {
  constexpr uint8_t masks[] = {0x3f, 0x06, 0x5b, 0x4f, 0x66,
                               0x6d, 0x7d, 0x07, 0x7f, 0x6f};
  return dash ? 0x40 : digit >= 0 && digit <= 9 ? masks[digit] : 0;
}

struct VfdBar { int x, y, w, h; };
inline constexpr VfdBar VFD_BARS[] = {
  {68,34,104,18}, {174,56,18,55}, {174,129,18,55},
  {68,188,104,18}, {48,129,18,55}, {48,56,18,55}, {68,111,104,18}
};

template<typename Display, typename Color>
inline void draw_vfd_bevel(Display &d, const VfdBar &bar, int inset, Color color) {
  const int x = bar.x + inset, y = bar.y + inset;
  const int w = bar.w - 2*inset, h = bar.h - 2*inset;
  // Three horizontal bands, with clipped corners for a beveled phosphor bar.
  constexpr int bevel = 3;
  d.filled_rectangle(x+bevel,y,w-2*bevel,bevel,color);
  d.filled_rectangle(x,y+bevel,w,h-2*bevel,color);
  d.filled_rectangle(x+bevel,y+h-bevel,w-2*bevel,bevel,color);
}

template<typename Display, typename Color>
inline void draw_vfd_segments(Display &d, uint8_t mask, Color halo, Color glow, Color core, Color off) {
  for (int i=0;i<7;++i) {
    const auto &bar = VFD_BARS[i];
    if (mask & (1u << i)) {
      draw_vfd_bevel(d,bar,0,halo);
      draw_vfd_bevel(d,bar,2,glow);
      draw_vfd_bevel(d,bar,5,core);
    } else {
      draw_vfd_bevel(d,bar,0,off);
    }
  }
}

}  // namespace orbdeck
