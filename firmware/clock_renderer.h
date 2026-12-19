#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include "esphome/components/display/display.h"
#include "scene_state.h"
#include "widget_state.h"
#include "widget_layout.h"
#include "clock_vfd.h"
#include "clock_vfd_segment.h"
#include "night_mode.h"
#include "clock_colors.h"
#include "clock_colon.h"
#include "clock_analog.h"

namespace orbdeck {

using esphome::Color;
using esphome::display::Display;

inline bool is_nixie_face(int face) { return face == 3 || face == 4; }

struct ClockFrame {
  int face = -1;
  int brightness = 100;
  uint32_t color = ORIGINAL_CLOCK_COLOR;
  int glyph[5] = {DASH, DASH, COLON_OFF, DASH, DASH};
  WidgetSlot widgets[5];
  int ampm = 0; // 0 = not shown, 1 = AM, 2 = PM
  int utc_seconds = -1;
};

// The generated ESPHome component declarations precede user includes.
// Keep this non-persistent render snapshot in C++ instead of YAML globals.
// All accesses are on the ESPHome main task.
inline ClockFrame &clock_frame() {
  static ClockFrame frame{};
  return frame;
}

inline bool &clock_render_ready() {
  static bool ready = false;
  return ready;
}

template<typename Time>
inline ClockFrame make_frame(const Time &now, int face, bool twelve_hour, float brightness,
                             std::size_t colon_mode = 0) {
  ClockFrame frame;
  frame.face = face;
  frame.brightness = clamp_brightness(brightness, 1, 100);
  if (face == NOTIFICATION_FACE || face == WIDGET_FACE) {
    if (now.is_valid()) frame.utc_seconds = static_cast<int>(now.timestamp % 86400);
    return frame;
  }
  if (face == 2) return frame;
  frame.glyph[2] = colon_glyph(colon_mode, now.is_valid(), now.is_valid() ? now.second : 0);
  if (!now.is_valid()) return frame;
  int hour = now.hour;
  if (twelve_hour) {
    frame.ampm = hour < 12 ? 1 : 2;
    hour %= 12;
    if (hour == 0) hour = 12;
  }
  frame.glyph[0] = twelve_hour && hour < 10 ? BLANK : hour / 10;
  frame.glyph[1] = hour % 10;
  frame.glyph[3] = now.minute / 10;
  frame.glyph[4] = now.minute % 10;
  return frame;
}

inline int analog_slot_time(const ClockFrame &frame, int slot) {
  const auto &widget = frame.widgets[slot];
  if (!widget.configured || !widget.fresh || widget.kind != WidgetKind::ANALOG) return -1;
  // The value was validated before storage and is a bounded ASCII integer.
  int offset = 0;
  const char *p = widget.value;
  const bool negative = *p == '-';
  if (negative || *p == '+') ++p;
  while (*p) offset = offset * 10 + *p++ - '0';
  return analog_local_time(frame.utc_seconds, negative ? -offset : offset, widget.progress == 1);
}

inline bool slot_changed(const ClockFrame &a, const ClockFrame &b, int slot) {
  if (a.face == b.face && (a.face == WIDGET_FACE || a.face == NOTIFICATION_FACE))
    return a.brightness != b.brightness || a.widgets[slot].revision != b.widgets[slot].revision ||
           a.widgets[slot].kind != b.widgets[slot].kind ||
           std::strcmp(a.widgets[slot].value, b.widgets[slot].value) != 0 ||
           analog_slot_time(a, slot) != analog_slot_time(b, slot);
  return a.face != b.face || a.brightness != b.brightness || a.color != b.color ||
         a.glyph[slot] != b.glyph[slot] || (slot == 2 && a.ampm != b.ampm);
}

inline Color dim(Color c, int brightness) {
  return Color(c.r * brightness / 100, c.g * brightness / 100, c.b * brightness / 100);
}

inline Color clock_rgb(uint32_t rgb) {
  return Color((rgb >> 16) & 255u, (rgb >> 8) & 255u, rgb & 255u);
}

inline void draw_segments(Display &d, int glyph, Color lit, Color unlit) {
  // A-G in clockwise order from top; G is the middle bar.
  constexpr uint8_t masks[] = {0x3f, 0x06, 0x5b, 0x4f, 0x66,
                               0x6d, 0x7d, 0x07, 0x7f, 0x6f};
  const uint8_t bits = glyph >= 0 && glyph <= 9 ? masks[glyph] : glyph == DASH ? 0x40 : 0;
  constexpr int rects[7][4] = {{66,35,108,14},{176,51,14,61},{176,128,14,61},
      {66,191,108,14},{50,128,14,61},{50,51,14,61},{66,113,108,14}};
  for (int i = 0; i < 7; ++i) {
    const auto &r = rects[i];
    d.filled_rectangle(r[0],r[1],r[2],r[3],bits & (1u << i) ? lit : unlit);
  }
}

// Original, low-memory procedural fallback when local photo assets are absent.
// Coordinates describe wire-like digit strokes rather than a digital segment font.
struct Point { int16_t x, y; };
inline constexpr Point digit_paths[10][16] = {
  {{92,42},{148,42},{172,64},{172,176},{148,198},{92,198},{68,176},{68,64},{92,42}},
  {{91,77},{120,42},{120,198}},
  {{70,78},{76,56},{98,42},{144,42},{168,62},{170,91},{150,114},{70,198},{172,198}},
  {{70,54},{98,42},{145,42},{169,62},{169,91},{148,113},{119,120},{148,124},{170,146},{170,174},{148,198},{98,198},{70,184}},
  {{149,198},{149,42},{65,143},{176,143}},
  {{170,42},{73,42},{73,117},{145,117},{169,139},{169,176},{145,198},{96,198},{70,183}},
  {{163,49},{139,42},{98,42},{72,69},{72,177},{96,198},{145,198},{170,175},{170,137},{145,115},{99,115},{72,137}},
  {{68,42},{174,42},{110,198}},
  {{98,42},{145,42},{167,62},{167,91},{143,120},{97,120},{72,91},{72,62},{98,42},{145,120},{172,146},{172,176},{148,198},{92,198},{68,176},{68,146}},
  {{168,105},{145,126},{96,126},{72,104},{72,65},{96,42},{145,42},{170,65},{170,174},{145,198},{98,198},{78,191}}
};
inline constexpr uint8_t path_counts[10] = {9,3,9,13,4,9,12,3,16,12};

inline void wire_line(Display &d, Point a, Point b, int radius, Color c) {
  int dx = b.x - a.x, dy = b.y - a.y;
  int steps = std::max(std::abs(dx), std::abs(dy));
  if (steps == 0) { d.filled_circle(a.x,a.y,radius,c); return; }
  for (int i = 0; i <= steps; i += std::max(1,radius))
    d.filled_circle(a.x + dx*i/steps, a.y + dy*i/steps, radius,c);
  d.filled_circle(b.x,b.y,radius,c);
}

inline void draw_wire_digit(Display &d, int glyph, int brightness) {
  if (glyph == BLANK) return;
  const Point dash[] = {{76,120},{164,120}};
  if (glyph != DASH && (glyph < 0 || glyph > 9)) return;
  const Point *points = glyph == DASH ? dash : digit_paths[glyph];
  const int count = glyph == DASH ? 2 : path_counts[glyph];
  constexpr int widths[] = {9,5,2};
  const Color colors[] = {dim(Color(48,9,0),brightness),
                          dim(Color(218,46,2),brightness),
                          dim(Color(255,172,46),brightness)};
  for (int layer = 0; layer < 3; ++layer) {
    for (int i = 1; i < count; ++i) {
      // The 8 has two loops. Skip the connecting move between them.
      if (glyph == 8 && i == 9) continue;
      wire_line(d,points[i-1],points[i],widths[layer],colors[layer]);
    }
    if (glyph == 8) wire_line(d,points[15],points[5],widths[layer],colors[layer]);
  }
}

inline void draw_ampm(Display &d, int ampm, Color c) {
  if (!ampm) return;
  constexpr uint8_t A[5] = {2,5,7,5,5};
  constexpr uint8_t P[5] = {6,5,6,4,4};
  constexpr uint8_t M[5] = {5,7,7,5,5};
  const uint8_t *letters[] = {ampm == 1 ? A : P,M};
  for (int l=0;l<2;++l)
    for (int y=0;y<5;++y)
      for (int x=0;x<3;++x)
        if (letters[l][y] & (4u >> x)) d.filled_rectangle(160+l*16+x*4,111+y*4,4,4,c);
}

inline void draw_bitmap_char(Display &d, int glyph, int x, int y, int step, int dot, Color lit) {
  // A small fixed 5x7 bitmap font, no external artwork or font cache.
  static constexpr uint8_t font[][7] = {
    {14,17,17,31,17,17,17}, // A
    {30,17,17,30,17,17,30}, // B
    {14,17,16,16,16,17,14}, // C
    {30,17,17,17,17,17,30}, // D
    {31,16,16,30,16,16,31}, // E
    {31,16,16,30,16,16,16}, // F
    {14,17,16,23,17,17,15}, // G
    {17,17,17,31,17,17,17}, // H
    {14,4,4,4,4,4,14}, // I
    {7,2,2,2,2,18,12}, // J
    {17,18,20,24,20,18,17}, // K
    {16,16,16,16,16,16,31}, // L
    {17,27,21,21,17,17,17}, // M
    {17,25,21,19,17,17,17}, // N
    {14,17,17,17,17,17,14}, // O
    {30,17,17,30,16,16,16}, // P
    {14,17,17,17,21,18,13}, // Q
    {30,17,17,30,20,18,17}, // R
    {15,16,16,14,1,1,30}, // S
    {31,4,4,4,4,4,4}, // T
    {17,17,17,17,17,17,14}, // U
    {17,17,17,17,17,10,4}, // V
    {17,17,17,21,21,27,17}, // W
    {17,17,10,4,10,17,17}, // X
    {17,17,10,4,4,4,4}, // Y
    {31,1,2,4,8,16,31}, // Z
    {14,17,19,21,25,17,14}, // 0
    {4,12,4,4,4,4,14}, // 1
    {14,17,1,2,4,8,31}, // 2
    {30,1,1,14,1,1,30}, // 3
    {2,6,10,18,31,2,2}, // 4
    {31,16,16,30,1,1,30}, // 5
    {14,16,16,30,17,17,14}, // 6
    {31,1,2,4,8,8,8}, // 7
    {14,17,17,14,17,17,14}, // 8
    {14,17,17,15,1,1,14}, // 9
    {4,4,4,4,4,0,4}, // !
    {0,0,0,31,0,0,0}, // -
    {14,17,1,2,4,0,4}, // ?
    {0,0,0,0,0,6,6}, // .
    {0,0,0,0,6,6,4}, // ,
    {17,2,4,8,17,0,0}, // %
    {1,1,2,4,8,16,16}, // /
    {0,4,4,31,4,4,0}, // +
    {0,6,6,0,6,6,0}, // :
    {14,10,14,0,0,0,0}, // degree sign
    {10,0,14,17,31,17,17}, // A umlaut
    {10,0,14,17,17,17,14}, // O umlaut
    {10,0,17,17,17,17,14}, // U umlaut
    {12,18,18,28,18,18,28}, // sharp s
    {0,0,17,17,17,30,16}, // micro
    {14,2,4,8,14,0,0}, // superscript 2
    {14,2,6,2,14,0,0}, // superscript 3
    {0,0,14,2,4,8,14}, // subscript 2
    {0,0,0,0,0,0,21}, // ellipsis
  };
  int index = glyph >= 'A' && glyph <= 'Z' ? glyph - 'A' :
              glyph >= '0' && glyph <= '9' ? 26 + glyph - '0' :
              glyph == '!' ? 36 : glyph == '-' ? 37 : glyph == '?' ? 38 :
              glyph == '.' ? 39 : glyph == ',' ? 40 : glyph == '%' ? 41 :
              glyph == '/' ? 42 : glyph == '+' ? 43 : glyph == ':' ? 44 : glyph == DEGREE_GLYPH ? 45 :
              glyph == 0xC4 ? 46 : glyph == 0xD6 ? 47 : glyph == 0xDC ? 48 :
              glyph == 0xDF ? 49 : glyph == 0xB5 ? 50 : glyph == 0xB2 ? 51 :
              glyph == 0xB3 ? 52 : glyph == SUBSCRIPT_TWO_GLYPH ? 53 : glyph == ELLIPSIS_GLYPH ? 54 : -1;
  if (index < 0) return;
  for (int row = 0; row < 7; ++row)
    for (int col = 0; col < 5; ++col)
      if (font[index][row] & (16u >> col))
        d.filled_rectangle(x + col*step,y + row*step,dot,dot,lit);
}

inline void draw_widget_text(Display &d, const char *text, TextBand band, Color color) {
  const int n = static_cast<int>(std::strlen(text));
  const auto pos = fit_widget_text(n, band);
  if (!pos.step) return;
  for (int i = 0; i < n; ++i)
    draw_bitmap_char(d, static_cast<unsigned char>(text[i]),
                     pos.x+i*6*pos.step, pos.y, pos.step, pos.dot, color);
}

// Weather icon geometry: original procedural shapes, no image assets.
inline void draw_weather_icon(Display &d, int condition, Color accent) {
  const Color black(0,0,0);
  switch (condition) {
    case 1:
      d.filled_circle(120,105,19,accent);
      d.line(120,81,120,73,accent);
      d.line(120,129,120,137,accent);
      d.line(96,105,88,105,accent);
      d.line(144,105,152,105,accent);
      d.line(103,88,97,82,accent);
      d.line(137,88,143,82,accent);
      d.line(103,122,97,128,accent);
      d.line(137,122,143,128,accent);
      break;
    case 2:
      d.filled_circle(119,103,30,accent);
      d.filled_circle(133,90,27,black);
      break;
    case 3:
      d.filled_circle(100,91,15,accent);
      d.line(100,71,100,63,accent);
      d.line(100,111,100,119,accent);
      d.line(80,91,72,91,accent);
      d.line(120,91,128,91,accent);
      d.line(86,77,80,71,accent);
      d.line(114,77,120,71,accent);
      d.line(86,105,80,111,accent);
      d.line(114,105,120,111,accent);
      d.filled_circle(108,113,18,black);
      d.filled_circle(125,100,26,black);
      d.filled_circle(152,111,22,black);
      d.filled_rectangle(105,111,49,20,black);
      d.filled_circle(108,113,15,accent);
      d.filled_circle(125,100,23,accent);
      d.filled_circle(152,111,19,accent);
      d.filled_rectangle(107,111,48,17,accent);
      break;
    case 4:
      d.filled_circle(96,105,15,accent);
      d.filled_circle(113,92,23,accent);
      d.filled_circle(140,103,19,accent);
      d.filled_rectangle(95,103,48,17,accent);
      break;
    case 5:
      d.filled_circle(96,97,15,accent);
      d.filled_circle(113,84,23,accent);
      d.filled_circle(140,95,19,accent);
      d.filled_rectangle(95,95,48,17,accent);
      d.line(91,120,85,132,accent);
      d.line(119,120,113,132,accent);
      d.line(147,120,141,132,accent);
      break;
    case 6:
      d.filled_circle(96,97,15,accent);
      d.filled_circle(113,84,23,accent);
      d.filled_circle(140,95,19,accent);
      d.filled_rectangle(95,95,48,17,accent);
      d.line(91,120,85,132,accent);
      d.line(110,120,104,132,accent);
      d.line(129,120,123,132,accent);
      d.line(148,120,142,132,accent);
      d.line(103,125,97,137,accent);
      d.line(139,125,133,137,accent);
      break;
    case 7:
      d.filled_circle(96,97,15,accent);
      d.filled_circle(113,84,23,accent);
      d.filled_circle(140,95,19,accent);
      d.filled_rectangle(95,95,48,17,accent);
      d.line(94,124,106,124,accent);
      d.line(100,118,100,130,accent);
      d.line(96,120,104,128,accent);
      d.line(96,128,104,120,accent);
      d.line(134,124,146,124,accent);
      d.line(140,118,140,130,accent);
      d.line(136,120,144,128,accent);
      d.line(136,128,144,120,accent);
      break;
    case 8:
      d.filled_circle(96,97,15,accent);
      d.filled_circle(113,84,23,accent);
      d.filled_circle(140,95,19,accent);
      d.filled_rectangle(95,95,48,17,accent);
      d.line(91,120,85,132,accent);
      d.line(134,124,146,124,accent);
      d.line(140,118,140,130,accent);
      d.line(136,120,144,128,accent);
      d.line(136,128,144,120,accent);
      break;
    case 9:
      d.filled_circle(96,97,15,accent);
      d.filled_circle(113,84,23,accent);
      d.filled_circle(140,95,19,accent);
      d.filled_rectangle(95,95,48,17,accent);
      d.line(124,113,111,125,accent);
      d.line(111,125,124,125,accent);
      d.line(124,125,115,137,accent);
      break;
    case 10:
      d.filled_circle(96,97,15,accent);
      d.filled_circle(113,84,23,accent);
      d.filled_circle(140,95,19,accent);
      d.filled_rectangle(95,95,48,17,accent);
      d.line(124,113,111,125,accent);
      d.line(111,125,124,125,accent);
      d.line(124,125,115,137,accent);
      d.line(91,120,85,132,accent);
      d.line(150,120,144,132,accent);
      break;
    case 11:
      d.filled_circle(96,97,15,accent);
      d.filled_circle(113,84,23,accent);
      d.filled_circle(140,95,19,accent);
      d.filled_rectangle(95,95,48,17,accent);
      d.filled_circle(96,126,4,accent);
      d.filled_circle(120,132,4,accent);
      d.filled_circle(144,126,4,accent);
      break;
    case 12:
      d.filled_circle(96,93,15,accent);
      d.filled_circle(113,80,23,accent);
      d.filled_circle(140,91,19,accent);
      d.filled_rectangle(95,91,48,17,accent);
      d.line(80,115,160,115,accent);
      d.line(90,125,150,125,accent);
      d.line(100,135,140,135,accent);
      break;
    case 13:
      d.line(79,98,152,98,accent);
      d.line(152,98,159,91,accent);
      d.line(159,91,152,84,accent);
      d.line(93,110,164,110,accent);
      d.line(164,110,171,117,accent);
      d.line(171,117,164,124,accent);
      d.line(76,123,128,123,accent);
      break;
    case 14:
      d.filled_circle(86,91,15,accent);
      d.filled_circle(103,78,23,accent);
      d.filled_circle(130,89,19,accent);
      d.filled_rectangle(85,89,48,17,accent);
      d.line(80,113,160,113,accent);
      d.line(160,113,168,120,accent);
      d.line(168,120,160,127,accent);
      d.line(90,128,140,128,accent);
      break;
    default: draw_widget_text(d,"?",{70,138,8,90},accent); break;
  }
}

// Stable icon IDs 1–12, original 16x16 monochrome row masks.
inline constexpr uint16_t WIDGET_ICONS[][16] = {
  {0,992,556,544,672,684,672,672,1004,2032,1712,3224,1712,1904,992,128}, // temperature
  {0,0,0,4096,14434,14434,31748,31748,65032,65032,65040,31766,14374,0,0,0}, // humidity
  {0,124,248,496,992,1984,3968,8184,4088,496,992,960,1920,1792,3584,0}, // power
  {0,0,0,0,32764,16388,24564,24566,24566,24566,24564,16388,32764,0,0,0}, // battery
  {0,0,2016,14364,24582,32769,4080,14364,8196,960,1056,0,128,448,128,0}, // wifi
  {0,0,32766,16386,16386,16386,16386,16386,16386,16386,16386,32766,384,384,4080,0}, // computer
  {0,32766,22770,22770,32766,0,32766,22770,22770,32766,0,32766,22770,22770,32766,0}, // server
  {0,32766,16386,17346,17346,24570,17346,16770,16514,16706,16930,18418,24570,16386,32766,0}, // printer
  {0,32,112,248,7416,16120,32752,16320,8188,1022,2047,4030,3996,3968,1792,512}, // fan
  {0,128,2032,3960,3096,3096,6156,3096,3096,4088,2032,992,0,992,0,448}, // light
  {0,0,0,256,896,896,1984,1984,4064,4064,4064,1984,896,0,0,0}, // water: centered humidity droplet without percent
  {0,0,8,22,32740,0,8,22,32740,0,8,22,32740,0,0,0}, // air
};
inline void draw_sensor_icon(Display &d, int id, Color accent) {
  if (id < 1 || id > 12) return;
  for (int y=0; y<16; ++y)
    for (int x=0; x<16; ++x)
      if (WIDGET_ICONS[id-1][y] & (0x8000u >> x))
        d.filled_rectangle(88+4*x,72+4*y,4,4,accent);
}

// MDI: 24×24 row-major, MSB first. Draw horizontal runs to reduce SPI work.
inline void draw_mdi_icon(Display &d, const uint8_t *mask, Color accent) {
  for_each_mdi_run(mask, [&](int x, int y, int width, int height) {
    d.filled_rectangle(x,y,width,height,accent);
  });
}

// Reuse the bitmap font and the bounded widget storage for calendar layouts.
inline void draw_month_digit(Display &d, int digit, int x, int y, Color color) {
  for (int row = 0; row < 5; ++row)
    for (int col = 0; col < 3; ++col)
      if (MONTH_DIGITS[digit][row] & (4 >> col))
        d.filled_rectangle(x+col*2,y+row*3,2,3,color);
}

inline void draw_month(Display &d, const WidgetSlot &slot, Color accent, Color white, Color muted) {
  draw_widget_text(d,slot.label,{25,52,3,154},accent);
  const bool german = slot.unit[0] == 'K';
  const char *weekdays = german ? "MODIMIDOFRSASO" : "MOTUWETHFRSASU";
  // Seven columns, six possible rows; all corners fit the round display.
  for (int col = 0; col < 7; ++col) {
    const char *names = weekdays;
    const int x = 54 + col*22;
    draw_bitmap_char(d,names[col*2],x-5,56,1,1,col>=5?accent:muted);
    draw_bitmap_char(d,names[col*2+1],x+1,56,1,1,col>=5?accent:muted);
  }
  d.line(43,69,197,69,muted);
  const int current = (slot.value[0]-'0')*10 + slot.value[1]-'0';
  const int days = (slot.value[3]-'0')*10 + slot.value[4]-'0';
  for (int day = 1; day <= days; ++day) {
    const auto cell = month_cell(slot.progress,day);
    const int x = cell.x, y = cell.y;
    const bool active = current == day;
    if (active) d.filled_rectangle(x-9,y-1,18,17,accent);
    const Color color = active ? Color(0,0,0) : white;
    if (day >= 10) draw_month_digit(d,day/10,x-7,y,color);
    draw_month_digit(d,day%10,day>=10?x+1:x-3,y,color);
  }
  draw_widget_text(d,slot.unit,{199,214,2,100},muted);
}

inline void agenda_part(char *dst, const uint8_t *src, size_t count) {
  std::memcpy(dst,src,count);
  while (count && dst[count-1] == ' ') --count;
  dst[count] = 0;
}
inline void draw_agenda(Display &d, const WidgetSlot &slot, Color accent, Color white, Color muted) {
  if (slot.sample_count != 32) return;
  draw_widget_text(d,slot.label,{24,49,3,146},accent);
  char stamp[6], title[11];
  agenda_part(stamp,slot.samples,5);
  agenda_part(title,slot.samples+5,10);
  draw_widget_text(d,stamp,{54,88,4,162},white);
  draw_widget_text(d,title,{90,117,3,182},muted);
  agenda_part(stamp,slot.samples+15,5);
  agenda_part(title,slot.samples+20,10);
  if (stamp[0]) {
    d.line(33,122,207,122,muted);
    draw_widget_text(d,stamp,{130,158,4,162},white);
    draw_widget_text(d,title,{159,188,3,160},muted);
  }
  const int extra = (slot.samples[30]-'0')*10 + slot.samples[31]-'0';
  if (extra) {
    // Keep the footer short, and omit a leading zero for single-digit counts.
    char count[5] = {'+',char('0'+extra/10),char('0'+extra%10),0,0};
    if (extra == 99) count[3] = '+';
    if (extra<10) { count[1]=count[2]; count[2]=0; }
    draw_widget_text(d,count,{195,213,2,90},accent);
  }
}

inline void draw_widget(Display &d, const WidgetSlot &slot, int brightness, int panel = -1) {
  const auto muted = dim(Color(130,145,155),brightness);
  const auto accent = dim(Color((slot.rgb >> 16)&255, (slot.rgb >> 8)&255, slot.rgb&255),brightness);
  const auto white = dim(Color(240,240,240),brightness);
  const auto track = dim(Color(30,40,47),brightness);
  if (slot.configured && slot.kind == WidgetKind::EMPTY && slot.fresh && !slot.value[0])
    return;
  d.circle(120,120,112,dim(Color(24,35,42),brightness));
  if (slot.kind == WidgetKind::EMPTY && slot.configured && slot.fresh) {
    draw_widget_text(d,slot.value,EMPTY_VALUE,muted);
    return;
  }
  if (!slot.configured || slot.kind == WidgetKind::EMPTY) {
    draw_widget_text(d,"NO DATA",EMPTY_VALUE,muted);
    return;
  }
  if (!slot.fresh) {
    if (slot.kind == WidgetKind::TEXT || slot.kind == WidgetKind::AGENDA || slot.kind == WidgetKind::MONTH) {
      draw_widget_text(d,"STALE",EMPTY_VALUE,muted);
      return;
    }
    draw_widget_text(d,slot.label,WIDGET_LABEL,accent);
    draw_widget_text(d,"--",WIDGET_VALUE,muted);
    draw_widget_text(d,"STALE",WIDGET_UNIT,muted);
    return;
  }
  if (slot.kind == WidgetKind::MONTH) { draw_month(d,slot,accent,white,muted); return; }
  if (slot.kind == WidgetKind::AGENDA) { draw_agenda(d,slot,accent,white,muted); return; }
  if (slot.kind == WidgetKind::TEXT) {
    const auto layout = fit_wrapped_text(slot.samples, slot.sample_count, slot.progress);
    for (int i = 0; i < layout.count; ++i) {
      const auto &line = layout.lines[i];
      for (int k = 0; k < line.length; ++k)
        draw_bitmap_char(d, slot.samples[line.offset+k], line.x+6*k*layout.step,
                         line.y, layout.step, layout.dot, accent);
    }
    return;
  }
  const bool has_unit = slot.unit[0] != '\0';
  if (slot.kind == WidgetKind::SPAN_PROGRESS) {
    d.filled_rectangle(10,100,220,40,track);
    const int width = span_bar_width(slot.progress);
    if (width > 0) d.filled_rectangle(10,100,width,40,accent);
    if (panel == 2) {
      draw_widget_text(d,slot.label,WIDGET_LABEL,muted);
      draw_widget_text(d,slot.value,SPAN_VALUE,accent);
    }
    return;
  }
  if (slot.kind == WidgetKind::LARGE) {
    draw_widget_text(d,slot.value,has_unit ? LARGE_VALUE : LARGE_VALUE_ONLY,accent);
    draw_widget_text(d,slot.unit,LARGE_UNIT,muted);
    return;
  }
  if (slot.kind == WidgetKind::ICON || slot.kind == WidgetKind::MDI_ICON) {
    draw_widget_text(d,slot.label,WEATHER_LABEL,accent);
    if (slot.kind == WidgetKind::MDI_ICON) draw_mdi_icon(d,slot.samples,accent);
    else draw_sensor_icon(d,slot.progress,accent);
    draw_widget_text(d,slot.value,WEATHER_VALUE,white);
    draw_widget_text(d,slot.unit,WEATHER_UNIT,muted);
    return;
  }
  if (slot.kind == WidgetKind::WEATHER) {
    draw_widget_text(d,slot.label,WEATHER_LABEL,accent);
    draw_weather_icon(d,slot.progress,accent);
    draw_widget_text(d,slot.value,WEATHER_VALUE,white);
    draw_widget_text(d,slot.unit,WEATHER_UNIT,muted);
    return;
  }
  if (slot.kind == WidgetKind::GAUGE) {
    static constexpr int16_t ring[][2] = {{50,190},{42,181},{35,171},{30,161},{25,149},{23,138},{21,126},{21,114},{23,102},{25,91},{30,79},{35,69},{42,59},{50,50},{59,42},{69,35},{79,30},{91,25},{102,23},{114,21},{126,21},{138,23},{149,25},{161,30},{171,35},{181,42},{190,50},{198,59},{205,69},{210,79},{215,91},{217,102},{219,114},{219,126},{217,138},{215,149},{210,161},{205,171},{198,181},{190,190}};
    const int active = (slot.progress * 40 + 50) / 100;
    for (int i = 0; i < 40; ++i)
      d.filled_circle(ring[i][0],ring[i][1],4,i < active ? accent : track);
    draw_widget_text(d,slot.label,GAUGE_LABEL,accent);
    draw_widget_text(d,slot.value,has_unit ? GAUGE_VALUE : GAUGE_VALUE_ONLY,white);
    draw_widget_text(d,slot.unit,GAUGE_UNIT,muted);
    return;
  }
  if (slot.kind == WidgetKind::SPAN_GRAPH) {
    d.line(18,158,222,158,track);
    for (int i = 1; i < slot.sample_count; ++i) {
      const int x0 = 18 + 204*(i-1)/(slot.sample_count-1);
      const int x1 = 18 + 204*i/(slot.sample_count-1);
      const int y0 = 156 - 82*slot.samples[i-1]/100;
      const int y1 = 156 - 82*slot.samples[i]/100;
      d.line(x0,y0,x1,y1,accent);
      d.line(x0,y0+1,x1,y1+1,accent);
    }
    if (panel == 2) {
      draw_widget_text(d,slot.label,WEATHER_LABEL,muted);
      draw_widget_text(d,slot.value,{164,192,4,160},white);
      draw_widget_text(d,slot.unit,WEATHER_UNIT,muted);
    }
    return;
  }
  if (slot.kind == WidgetKind::GRAPH) {
    draw_widget_text(d,slot.label,GRAPH_LABEL,accent);
    draw_widget_text(d,slot.value,has_unit ? GRAPH_VALUE : GRAPH_VALUE_ONLY,white);
    draw_widget_text(d,slot.unit,GRAPH_UNIT,muted);
    d.line(55,192,185,192,track);
    d.line(55,154,55,192,track);
    for (int i = 1; i < slot.sample_count; ++i) {
      const int x0 = 55 + 130*(i-1)/(slot.sample_count-1);
      const int x1 = 55 + 130*i/(slot.sample_count-1);
      const int y0 = 191 - 37*slot.samples[i-1]/100;
      const int y1 = 191 - 37*slot.samples[i]/100;
      d.line(x0,y0,x1,y1,accent);
      d.line(x0,y0+1,x1,y1+1,accent);
    }
    return;
  }
  draw_widget_text(d,slot.label,WIDGET_LABEL,accent);
  draw_widget_text(d,slot.value,has_unit ? WIDGET_VALUE : WIDGET_VALUE_ONLY,
                   slot.kind == WidgetKind::STATUS ? accent : white);
  draw_widget_text(d,slot.unit,WIDGET_UNIT,muted);
  if (slot.kind == WidgetKind::STATUS) {
    d.filled_circle(120,196,8,accent);
  } else if (slot.progress >= 0) {
    const int height = slot.kind == WidgetKind::PROGRESS ? 12 : 8;
    d.filled_rectangle(55,190,130,height,track);
    const int width = 130*slot.progress/100;
    if (width > 0) d.filled_rectangle(55,190,width,height,accent);
  }
}

inline void draw_analog_widget(Display &d, const WidgetSlot &widget, int bright, int time) {
  const Color lit = dim(clock_rgb(widget.rgb),bright);
  const Color muted = dim(clock_rgb(widget.rgb),bright / 3);
  const Color accent = dim(Color(255,82,82),bright);
  d.circle(120,120,112,dim(Color(24,35,42),bright));
  if (!widget.fresh) {
    draw_widget_text(d,"STALE",EMPTY_VALUE,lit);
    return;
  }
  for (int tick = 0; tick < 60; ++tick) {
    const bool major = tick % 5 == 0;
    const auto outer = analog_point(tick*12,105);
    const auto inner = analog_point(tick*12,major ? 92 : 100);
    if (major) wire_line(d,{static_cast<int16_t>(inner.x),static_cast<int16_t>(inner.y)},
                            {static_cast<int16_t>(outer.x),static_cast<int16_t>(outer.y)},1,lit);
    else d.line(inner.x,inner.y,outer.x,outer.y,muted);
  }
  draw_bitmap_char(d,'1',103,31,3,2,lit);
  draw_bitmap_char(d,'2',121,31,3,2,lit);
  draw_bitmap_char(d,'3',190,110,3,2,lit);
  draw_bitmap_char(d,'6',113,190,3,2,lit);
  draw_bitmap_char(d,'9',36,110,3,2,lit);
  if (time < 0) {
    draw_widget_text(d,"NO TIME",{102,138,4,175},lit);
    return;
  }
  if (std::strcmp(widget.label,"-") != 0)
    draw_widget_text(d,widget.label,{151,183,2,160},lit);
  const auto hands = analog_hands(time);
  const auto hour = analog_point(hands.hour,54);
  const auto minute = analog_point(hands.minute,80);
  wire_line(d,{120,120},{static_cast<int16_t>(hour.x),static_cast<int16_t>(hour.y)},4,lit);
  wire_line(d,{120,120},{static_cast<int16_t>(minute.x),static_cast<int16_t>(minute.y)},2,lit);
  if (widget.progress == 1) {
    const auto second = analog_point(hands.second,95);
    const auto tail = analog_point(hands.second+360,18);
    d.line(tail.x,tail.y,second.x,second.y,accent);
  }
  d.filled_circle(120,120,5,widget.progress == 1 ? accent : lit);
}

inline void draw_clock(Display &d, const ClockFrame &frame, int slot) {
  const int bright = frame.brightness;
  if (frame.face == 2) {
    const Color colors[] = {Color(180,0,0),Color(0,150,0),Color(0,0,180),Color(170,100,0),Color(120,0,150)};
    d.fill(dim(colors[slot],bright));
    for (int i=0;i<=slot;++i) d.filled_circle(120+(2*i-slot)*18,120,11,dim(Color(255,255,255),bright));
    return;
  }
  d.fill(Color(0,0,0));
  if (frame.face == WIDGET_FACE || frame.face == NOTIFICATION_FACE) {
    const auto &widget = frame.widgets[slot];
    if (widget.configured && widget.kind == WidgetKind::ANALOG)
      draw_analog_widget(d, widget, bright, analog_slot_time(frame, slot));
    else draw_widget(d, widget, bright, slot);
    return;
  }
  const int glyph = frame.glyph[slot];
  if (frame.face == DIGITAL_GLOW_FACE) {
    // Layered phosphor-like bars and a cyan-green center, no image assets.
    const auto palette = digital_glow_palette(frame.color);
    const auto halo = dim(clock_rgb(palette.halo),bright);
    const auto glow = dim(clock_rgb(palette.glow),bright);
    const auto core = dim(clock_rgb(palette.core),bright);
    const auto off = dim(clock_rgb(palette.off),bright);
    if (slot == 2) {
      if (glyph != COLON_HIDDEN) {
        for (int y : {87,153}) {
          if (glyph == COLON_ON) {
            d.filled_circle(120,y,14,halo);
            d.filled_circle(120,y,11,glow);
            d.filled_circle(120,y,8,core);
          } else {
            d.filled_circle(120,y,11,off);
          }
        }
      }
      draw_ampm(d,frame.ampm,core);
    } else if (glyph != BLANK) {
      draw_vfd_segments(d, vfd_mask(glyph, glyph == DASH), halo, glow, core, off);
    }
    return;
  }
  if (frame.face == VFD_FACE) {
    // Procedural fallback for builds without artwork, unsynced digits,
    // a blank leading digit or the 12-hour AM/PM center panel.
    if (glyph == BLANK) return;
    const auto off = dim(Color(29,48,47),bright);
    const auto ghost = dim(Color(19,33,33),bright);
    const auto halo = dim(Color(8,48,45),bright);
    const auto glow = dim(Color(53,201,180),bright);
    const auto core = dim(Color(205,255,242),bright);
    if (slot == 2) {
      if (glyph != COLON_HIDDEN) {
        for (int y : {87,153}) {
          if (glyph == COLON_ON) {
            d.filled_rectangle(107,y-13,26,26,halo);
            d.filled_rectangle(109,y-11,22,22,glow);
            d.filled_rectangle(111,y-9,18,18,core);
          } else {
            d.filled_rectangle(111,y-9,18,18,off);
          }
        }
      }
      draw_ampm(d,frame.ampm,core);
    } else {
      draw_glass_vfd(d, vfd_mask(glyph, glyph == DASH), off, ghost, halo, glow, core);
    }
    return;
  }
  if (frame.face == RETRO_LED_FACE) {
    // Match the red artwork in procedural-only builds and special glyphs.
    if (glyph == BLANK) return;
    const auto halo = dim(Color(44,0,0),bright);
    const auto glow = dim(Color(150,0,0),bright);
    const auto core = dim(Color(255,14,9),bright);
    const auto off = dim(Color(28,2,2),bright);
    if (slot == 2) {
      if (glyph != COLON_HIDDEN) {
        for (int y : {81,159}) {
          if (glyph == COLON_ON) {
            d.filled_rectangle(101,y-19,38,38,halo);
            d.filled_rectangle(105,y-15,30,30,glow);
            d.filled_rectangle(107,y-13,26,26,core);
          } else {
            d.filled_rectangle(107,y-13,26,26,off);
          }
        }
      }
      draw_ampm(d,frame.ampm,core);
    } else {
      draw_vfd_segments(d, vfd_mask(glyph, glyph == DASH), halo, glow, core, off);
    }
    return;
  }
  const bool nixie = is_nixie_face(frame.face);
  const Color lit = dim(nixie ? Color(255,132,22) : clock_rgb(digital_lit(frame.color)),bright);
  const Color unlit = dim(nixie ? Color(32,8,1) : clock_rgb(digital_unlit(frame.color)),bright);
  if (slot == 2) {
    if (glyph != COLON_HIDDEN) {
      for (int y : {87,153}) {
        if (nixie) d.filled_circle(120,y,14,unlit);
        d.filled_circle(120,y,10,glyph == COLON_ON ? lit : unlit);
      }
    }
    if (!nixie) draw_ampm(d,frame.ampm,lit);
  } else if (nixie) {
    d.circle(120,120,103,dim(Color(35,18,8),bright));
    draw_wire_digit(d,glyph,bright);
  } else if (glyph != BLANK) {
    draw_segments(d,glyph,lit,unlit);
  }
}
}  // namespace orbdeck
