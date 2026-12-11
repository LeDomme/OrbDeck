#pragma once

#include <cstddef>

namespace orbdeck {

// Artwork indices 0..11 and existing special glyphs must stay unchanged.
// Hidden is distinct from the dim artwork colon and from a blank digit.
enum Glyph : int { COLON_ON = 10, COLON_OFF = 11, DASH = 12, BLANK = 13, COLON_HIDDEN = 14 };

// Persisted select indices: append only.
enum class ColonMode : std::size_t { BLINKING = 0, STEADY = 1, OFF = 2 };

inline constexpr Glyph colon_glyph(std::size_t mode, bool time_valid, int second) {
  if (mode == static_cast<std::size_t>(ColonMode::OFF)) return COLON_HIDDEN;
  if (!time_valid || second < 0 || second > 59) return COLON_OFF;
  if (mode == static_cast<std::size_t>(ColonMode::STEADY)) return COLON_ON;
  return second % 2 == 0 ? COLON_ON : COLON_OFF;
}

}  // namespace orbdeck
