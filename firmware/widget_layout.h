#pragma once
#include <algorithm>

namespace orbdeck {

// Half-open vertical bands reserve space before choosing the glyph scale.
// A 5x7 glyph uses seven rows, with a one-pixel gap between pixel dots.
struct TextBand {
  int top, bottom, max_step, max_width;
};
struct TextLayout {
  int x, y, step, dot;
};

inline constexpr TextBand WIDGET_LABEL{34, 62, 4, 176};
inline constexpr TextBand WIDGET_VALUE{73, 143, 9, 176};
inline constexpr TextBand WIDGET_UNIT{153, 181, 4, 160};
inline constexpr TextBand WIDGET_VALUE_ONLY{78, 162, 9, 176};
inline constexpr TextBand GAUGE_LABEL{48, 76, 4, 144};
inline constexpr TextBand GAUGE_VALUE{84, 140, 8, 156};
inline constexpr TextBand GAUGE_UNIT{151, 179, 4, 144};
inline constexpr TextBand GAUGE_VALUE_ONLY{84, 160, 9, 156};
inline constexpr TextBand GRAPH_LABEL{29, 57, 4, 144};
inline constexpr TextBand GRAPH_VALUE{64, 113, 7, 164};
inline constexpr TextBand GRAPH_UNIT{120, 141, 3, 160};
inline constexpr TextBand GRAPH_VALUE_ONLY{64, 141, 9, 164};
inline constexpr TextBand EMPTY_VALUE{106, 134, 4, 176};

inline TextLayout fit_widget_text(int length, TextBand band) {
  if (length <= 0) return {0, 0, 0, 0};
  const int step = std::min({band.max_step, (band.bottom - band.top) / 7,
                             band.max_width / (6 * length - 1)});
  if (step <= 0) return {0, 0, 0, 0};
  const int width = (6 * length - 1) * step;
  return {(240 - width) / 2, band.top + (band.bottom - band.top - 7 * step) / 2,
          step, std::max(1, step - 1)};
}
}  // namespace orbdeck
