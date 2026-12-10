#pragma once

#include <cstddef>
#include <cstdint>

namespace orbdeck {

inline constexpr uint32_t LONG_PRESS_MS = 800;
enum class PressKind : uint8_t { NONE, SHORT, LONG };

class ButtonPress {
 public:
  void press(uint32_t now, bool ready) {
    if (!ready || armed_) return;
    started_ = now;
    armed_ = true;
  }
  PressKind release(uint32_t now) {
    if (!armed_) return PressKind::NONE;
    armed_ = false;
    return uint32_t(now - started_) >= LONG_PRESS_MS ? PressKind::LONG : PressKind::SHORT;
  }
 private:
  uint32_t started_ = 0;
  bool armed_ = false;
};

inline ButtonPress &physical_button(size_t index) {
  static ButtonPress buttons[3];
  return buttons[index]; // Called only with fixed GPIO indices 0..2.
}

// Persisted select indices: append new actions only, never reorder or reuse.
enum class ButtonAction : uint8_t {
  NONE, BRIGHTNESS_DOWN, BRIGHTNESS_UP, NEXT_FACE, PREVIOUS_FACE,
  TOGGLE_NIGHT_MODE, RETURN_DEFAULT, DISMISS_NOTIFICATION, REDRAW,
  TOGGLE_FORMAT, CLEAR_OVERRIDE, COUNT
};
inline constexpr ButtonAction button_action_from_index(size_t index) {
  return index < static_cast<size_t>(ButtonAction::COUNT)
      ? static_cast<ButtonAction>(index) : ButtonAction::NONE;
}
inline constexpr bool valid_button_number(int number) {
  return number >= 1 && number <= 3;
}

}  // namespace orbdeck
