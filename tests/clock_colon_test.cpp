#include "../firmware/clock_colon.h"
#include <cassert>
#include <limits>

using namespace orbdeck;

int main() {
  static_assert(COLON_ON == 10 && COLON_OFF == 11 && DASH == 12 && BLANK == 13);
  static_assert(COLON_HIDDEN >= 12 && COLON_HIDDEN != BLANK);
  for (int second = 0; second < 60; ++second) {
    assert(colon_glyph(0, true, second) == (second % 2 == 0 ? COLON_ON : COLON_OFF));
    assert(colon_glyph(1, true, second) == COLON_ON);
    assert(colon_glyph(2, true, second) == COLON_HIDDEN);
    assert(colon_glyph(0, false, second) == COLON_OFF);
    assert(colon_glyph(1, false, second) == COLON_OFF);
    assert(colon_glyph(2, false, second) == COLON_HIDDEN);
  }
  assert(colon_glyph(0, true, -1) == COLON_OFF);
  assert(colon_glyph(1, true, 60) == COLON_OFF);
  assert(colon_glyph(2, true, -1) == COLON_HIDDEN);
  assert(colon_glyph(99, true, 2) == COLON_ON);
  assert(colon_glyph(std::numeric_limits<std::size_t>::max(), true, 3) == COLON_OFF);
}
