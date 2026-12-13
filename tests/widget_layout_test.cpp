#include "../firmware/widget_layout.h"
#include <cassert>

using namespace orbdeck;
int main() {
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
