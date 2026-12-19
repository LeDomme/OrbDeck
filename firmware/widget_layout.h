#pragma once
#include <algorithm>
#include <cstdint>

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

// Compact, solid 3x5 calendar digits. The 14-pixel two-digit width
// leaves eight pixels between adjacent dates on the 22-pixel column pitch.
inline constexpr uint8_t MONTH_DIGITS[10][5] = {
  {7,5,5,5,7},
  {2,6,2,2,7},
  {7,1,7,4,7},
  {7,1,7,1,7},
  {5,5,7,1,1},
  {7,4,7,1,7},
  {7,4,7,5,7},
  {7,1,2,2,2},
  {7,5,7,5,7},
  {7,5,7,1,7}
};
struct MonthCell { int x, y; };
inline constexpr MonthCell month_cell(int weekday, int day) {
  const int pos = weekday + day - 1;
  return {54 + pos%7*22, 77 + pos/7*20};
}
inline constexpr int MONTH_DAY_WIDTH = 14;
inline constexpr int MONTH_DAY_HEIGHT = 15;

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
// A bounded, allocation-free layout. Offsets refer to decoded single-byte glyphs.
// Try largest glyph scale first; at the same scale prefer the widest wrap.
struct WrappedLine { int offset, length, x, y; };
struct WrappedTextLayout {
  int step = 0, dot = 0, count = 0;
  WrappedLine lines[4] = {};
};

// Format -1 preserves the original automatic centered four-line layout.
// Codes 0..35 encode alignment (center/left/right), size cap, and line limit.
inline WrappedTextLayout fit_wrapped_text(const uint8_t *text, int length, int format = -1) {
  if (length <= 0 || length > 32 || format < -1 || format > 35) return {};
  const int alignment = format < 0 ? 0 : format / 12;
  const int size = format < 0 ? 0 : (format / 4) % 3;
  // Medium and Small must visibly differ for ordinary four-letter labels.
  const int max_step = size == 1 ? 6 : size == 2 ? 4 : 26;
  const int max_lines = format < 0 ? 4 : format % 4 + 1;
  for (int step = max_step; step >= 1; --step) {
    for (int cols = std::min(length, (210 / step + 1) / 6); cols >= 1; --cols) {
      WrappedTextLayout out;
      out.step = step;
      out.dot = std::max(1, step - 1);
      int pos = 0;
      while (pos < length && out.count < max_lines) {
        while (pos < length && text[pos] == ' ') ++pos;
        if (pos == length) break;
        int end = std::min(pos + cols, length);
        if (end < length && text[end] != ' ') {
          int split = end;
          while (split > pos && text[split - 1] != ' ') --split;
          if (split > pos) end = split;
          else {
            // Keep normal words whole; only split a word longer than 10 glyphs.
            int word_end = end;
            while (word_end < length && text[word_end] != ' ') ++word_end;
            int word_start = pos;
            while (word_start > 0 && text[word_start-1] != ' ') --word_start;
            if (word_end - word_start <= 10) break;
          }
        }
        int visible = end;
        while (visible > pos && text[visible - 1] == ' ') --visible;
        if (visible > pos) out.lines[out.count++] = {pos, visible-pos, 0, 0};
        pos = end;
      }
      while (pos < length && text[pos] == ' ') ++pos;
      if (pos != length || out.count == 0) continue;
      const int height = (9*out.count - 2)*step;
      if (height > 210) continue;
      const int top = (240-height)/2;
      // Align against the shared safe text area at the top/bottom of the
      // block, rather than the widest line. Single-line alignment works too.
      int block_x = 15;
      if (alignment) {
        const int last = top + (9*out.count-3)*step + out.dot - 1;
        while (block_x < 120 &&
               (!inside_text_circle(block_x,top,105) || !inside_text_circle(block_x,last,105))) ++block_x;
      }
      bool fits = true;
      for (int i = 0; i < out.count; ++i) {
        auto &line = out.lines[i];
        line.x = alignment == 1 ? block_x : alignment == 2 ? 240-block_x-(6*line.length-2)*step-out.dot+1
                                                            : (240-(6*line.length-1)*step)/2;
        line.y = top + 9*i*step;
        const int right = line.x + (6*line.length-2)*step + out.dot - 1;
        const int bottom = line.y + 6*step + out.dot - 1;
        if (!inside_text_circle(line.x,line.y,105) ||
            !inside_text_circle(right,line.y,105) ||
            !inside_text_circle(line.x,bottom,105) ||
            !inside_text_circle(right,bottom,105)) { fits = false; break; }
      }
      if (fits) return out;
    }
  }
  return {};
}
}  // namespace orbdeck
