#pragma once
#include <algorithm>

namespace orbdeck {

// Half-open vertical bands reserve space before choosing the glyph scale.
// The circle constrains the complete text rectangle, including its corners.
struct TextBand {
  int top, bottom, max_step, max_width;
  int radius = 105;
};
struct TextLayout {
  int x, y, step, dot;
};

inline constexpr TextBand WIDGET_LABEL{44, 72, 4, 176};
inline constexpr TextBand WIDGET_VALUE{78, 148, 9, 176};
inline constexpr TextBand WIDGET_UNIT{156, 184, 4, 160};
inline constexpr TextBand WIDGET_VALUE_ONLY{78, 162, 9, 176};
inline constexpr TextBand GAUGE_LABEL{65, 86, 4, 144, 90};
inline constexpr TextBand GAUGE_VALUE{91, 147, 8, 156, 90};
inline constexpr TextBand GAUGE_UNIT{155, 183, 4, 144, 90};
inline constexpr TextBand GAUGE_VALUE_ONLY{91, 161, 9, 156, 90};
inline constexpr TextBand GRAPH_LABEL{44, 65, 4, 144};
inline constexpr TextBand GRAPH_VALUE{70, 119, 7, 164};
inline constexpr TextBand GRAPH_UNIT{126, 147, 3, 160};
inline constexpr TextBand GRAPH_VALUE_ONLY{70, 147, 9, 164};
inline constexpr TextBand EMPTY_VALUE{106, 134, 4, 176};
inline constexpr TextBand WEATHER_LABEL{35, 59, 3, 155};
inline constexpr TextBand WEATHER_VALUE{146, 184, 5, 170};
inline constexpr TextBand WEATHER_UNIT{191, 210, 3, 135};
inline constexpr TextBand LARGE_VALUE{57, 149, 13, 194};
inline constexpr TextBand LARGE_UNIT{158, 193, 5, 158};
inline constexpr TextBand LARGE_VALUE_ONLY{58, 182, 17, 198};
inline constexpr TextBand SPAN_VALUE{150, 202, 7, 160};

inline constexpr int span_bar_width(int segment_percent) {
  return 220 * std::clamp(segment_percent, 0, 100) / 100;
}

inline bool inside_text_circle(int x, int y, int radius) {
  const int dx = x - 120, dy = y - 120;
  return dx*dx + dy*dy <= radius*radius;
}

inline TextLayout fit_widget_text(int length, TextBand band) {
  if (length <= 0 || length > 10) return {0, 0, 0, 0};
  const int max_step = std::min({band.max_step, (band.bottom - band.top) / 7,
                                 band.max_width / (6 * length - 1)});
  for (int step = max_step; step > 0; --step) {
    const int width = (6 * length - 1) * step;
    const int x = (240 - width) / 2;
    const int y = band.top + (band.bottom - band.top - 7 * step) / 2;
    const int dot = std::max(1, step - 1);
    const int right = x + (6*length-2)*step + dot - 1;
    const int bottom = y + 6*step + dot - 1;
    if (inside_text_circle(x,y,band.radius) &&
        inside_text_circle(right,y,band.radius) &&
        inside_text_circle(x,bottom,band.radius) &&
        inside_text_circle(right,bottom,band.radius))
      return {x,y,step,dot};
  }
  return {0,0,0,0};
}
}  // namespace orbdeck
