#include "../firmware/widget_layout.h"
#include <cassert>
#include <cstring>
#include <string>

using namespace orbdeck;
int main() {
  // All possible month grids, including a 31-day month beginning on Sunday.
  for (int weekday = 0; weekday < 7; ++weekday) {
    for (int day = 1; day <= 31; ++day) {
      const auto cell = month_cell(weekday,day);
      for (int x : {cell.x-9, cell.x+8})
        for (int y : {cell.y-1, cell.y+15})
          assert(inside_text_circle(x,y,105));
      if ((weekday+day-1)%7 != 6 && day < 31) {
        const auto next = month_cell(weekday,day+1);
        assert(next.x-cell.x-MONTH_DAY_WIDTH == 8);
        assert(next.x-9-(cell.x+8) == 5);
      }
      if (day+7 <= 31) {
        const auto next = month_cell(weekday,day+7);
        assert(next.y-cell.y-MONTH_DAY_HEIGHT == 5);
      }
    }
  }
  const auto wrapped = [](const std::string &text) {
    return fit_wrapped_text(reinterpret_cast<const uint8_t *>(text.c_str()), static_cast<int>(text.size()));
  };
  assert(wrapped("").count == 0);
  assert(wrapped(std::string(33, 'A')).count == 0);
  const auto online = wrapped("ONLINE");
  assert(online.count == 1 && online.lines[0].length == 6 && online.step > 0);
  const auto ready = wrapped("DRUCK FERTIG");
  assert(ready.count == 2 && ready.lines[0].length == 5 && ready.lines[1].length == 6);
  for (const std::string &text : {std::string("ONLINE"), std::string("DRUCK FERTIG"),
          std::string("GARAGE TOR IST OFFEN"), std::string(32,'A'), std::string("A B C D E F G H I J")}) {
    const auto fit = wrapped(text);
    assert(fit.count >= 1 && fit.count <= 4 && fit.step > 0);
    std::string actual, expected;
    for (char ch : text) if (ch != ' ') expected += ch;
    for (int i = 0; i < fit.count; ++i) {
      const auto &line = fit.lines[i];
      for (int j = 0; j < line.length; ++j) if (text[line.offset+j] != ' ') actual += text[line.offset+j];
      const int right = line.x + (6*line.length-2)*fit.step + fit.dot - 1;
      const int bottom = line.y + 6*fit.step + fit.dot - 1;
      for (int x : {line.x, right})
        for (int y : {line.y, bottom}) assert(inside_text_circle(x,y,105));
    }
    assert(actual == expected);
  }
  // Typical short labels must visibly change size, not just single glyphs.
  for (int align = 0; align < 3; ++align) {
    for (const std::string text : {"OK", "TEST"}) {
      const auto *glyphs = reinterpret_cast<const uint8_t *>(text.data());
      const int two_lines = align*12 + 1;
      const auto large = fit_wrapped_text(glyphs, text.size(), two_lines);
      const auto medium = fit_wrapped_text(glyphs, text.size(), two_lines+4);
      const auto small = fit_wrapped_text(glyphs, text.size(), two_lines+8);
      assert(large.step == (text == "OK" ? 16 : 8));
      assert(medium.step == 6 && small.step == 4);
      assert(large.count == 1 && medium.count == 1 && small.count == 1);
    }
  }
  // All supported permutations must retain every glyph and fit the circle,
  // align within one common text block, and obey scale and line caps.
  for (int format = 0; format <= 35; ++format) {
    for (const std::string text : {"DRUCK FERTIG", "GARAGE TOR IST OFFEN", "A B C D E F G H I J", "ABCDEFGHIJKLMNOPQRSTUVWXYZ123456"}) {
      const auto fit = fit_wrapped_text(reinterpret_cast<const uint8_t *>(text.data()), text.size(), format);
      assert(fit.count > 0 && fit.count <= format%4+1 && fit.step > 0);
      assert(fit.step <= ((format/4)%3 == 1 ? 6 : (format/4)%3 == 2 ? 4 : 26));
      const int align = format/12;
      std::string actual, expected;
      for (char ch : text) if (ch != ' ') expected += ch;
      for (int i = 0; i < fit.count; ++i) {
        const auto &line = fit.lines[i];
        const int right = line.x + (6*line.length-2)*fit.step + fit.dot - 1;
        const int bottom = line.y + 6*fit.step + fit.dot - 1;
        for (int x : {line.x, right}) for (int y : {line.y, bottom}) assert(inside_text_circle(x,y,105));
        if (align == 1) assert(line.x == fit.lines[0].x);
        if (align == 2) assert(line.x+6*line.length*fit.step == fit.lines[0].x+6*fit.lines[0].length*fit.step);
        for (int j=0;j<line.length;++j) if (text[line.offset+j]!=' ') actual += text[line.offset+j];
      }
      assert(actual == expected);
    }
  }
  assert(fit_wrapped_text(reinterpret_cast<const uint8_t *>("A"),1,36).count == 0);
  const TextBand bands[] = {WIDGET_LABEL, WIDGET_VALUE, WIDGET_UNIT, WIDGET_VALUE_ONLY,
                           GAUGE_LABEL, GAUGE_VALUE, GAUGE_UNIT, GAUGE_VALUE_ONLY,
                           GRAPH_LABEL, GRAPH_VALUE, GRAPH_UNIT, GRAPH_VALUE_ONLY, EMPTY_VALUE,
                           WEATHER_LABEL, WEATHER_VALUE, WEATHER_UNIT, LARGE_VALUE, LARGE_UNIT, LARGE_VALUE_ONLY, SPAN_VALUE};
  for (const auto band : bands) {
    assert(fit_widget_text(0, band).step == 0);
    for (int n = 1; n <= 10; ++n) {
      const auto p = fit_widget_text(n, band);
      assert(p.step > 0);
      assert(p.y >= band.top);
      assert(p.y + 6*p.step + p.dot <= band.bottom);
      assert(p.x >= 0);
      assert(p.x + (6*n-2)*p.step + p.dot <= 240);
      const int right = p.x + (6*n-2)*p.step + p.dot - 1;
      const int bottom = p.y + 6*p.step + p.dot - 1;
      for (int x : {p.x, right})
        for (int y : {p.y, bottom})
          assert(inside_text_circle(x, y, band.radius));
    }
  }
  assert(span_bar_width(0) == 0 && span_bar_width(60) == 132 && span_bar_width(100) == 220);
  assert(span_bar_width(-1) == 0 && span_bar_width(101) == 220);
  assert(WIDGET_LABEL.bottom + 6 <= WIDGET_VALUE.top);
  assert(WIDGET_VALUE.bottom + 8 <= WIDGET_UNIT.top);
  assert(WIDGET_UNIT.bottom + 6 <= 190);
  assert(GAUGE_LABEL.bottom + 5 <= GAUGE_VALUE.top);
  assert(GAUGE_VALUE.bottom + 8 <= GAUGE_UNIT.top);
  assert(GRAPH_LABEL.bottom + 5 <= GRAPH_VALUE.top);
  assert(GRAPH_VALUE.bottom + 7 <= GRAPH_UNIT.top);
  assert(GRAPH_UNIT.bottom + 7 <= 154);
  assert(WEATHER_VALUE.bottom + 7 <= WEATHER_UNIT.top);
  assert(LARGE_VALUE.bottom + 9 <= LARGE_UNIT.top);
  assert(fit_widget_text(3,LARGE_VALUE).step > fit_widget_text(3,WIDGET_VALUE).step);
  assert(fit_widget_text(2,LARGE_VALUE_ONLY).step > fit_widget_text(2,WIDGET_VALUE_ONLY).step);
  assert(fit_widget_text(2, WEATHER_UNIT).step == 2); // degree and C
  assert(fit_widget_text(6, WIDGET_LABEL).step == 4); // SERVER
  assert(fit_widget_text(8, GRAPH_LABEL).step == 3); // COMPUTER
  assert(fit_widget_text(8, GAUGE_LABEL).step == 3); // CO2 BURO
  // Preserve the pixel scale of the five on-device examples.
  assert(fit_widget_text(4, WIDGET_VALUE).step == 7); // 21.5
  assert(fit_widget_text(3, GAUGE_VALUE).step == 8);  // 826
  assert(fit_widget_text(2, WIDGET_VALUE).step == 9); // 72
  assert(fit_widget_text(6, WIDGET_VALUE_ONLY).step == 5); // ONLINE
  assert(fit_widget_text(3, GRAPH_VALUE).step == 7); // 385
}
