#include "../firmware/button_controls.h"
#include <cassert>
#include <limits>

using namespace orbdeck;

int main() {
  ButtonPress left, middle, right;
  assert(left.release(100) == PressKind::NONE);
  left.press(100, false);
  assert(left.release(1000) == PressKind::NONE);
  left.press(2000, true);
  assert(left.release(2001) == PressKind::SHORT);
  assert(left.release(2002) == PressKind::NONE);
  left.press(3000, true);
  assert(left.release(3799) == PressKind::SHORT);
  left.press(4000, true);
  assert(left.release(4800) == PressKind::LONG);
  assert(left.release(6000) == PressKind::NONE);
  left.press(7000, true);
  left.press(7500, true); // duplicate press must not reset duration
  middle.press(7600, true);
  right.press(7700, true);
  assert(left.release(7800) == PressKind::LONG);
  assert(right.release(7900) == PressKind::SHORT);
  assert(middle.release(8400) == PressKind::LONG);
  left.press(0xffffff00u, true);
  assert(left.release(0x00000010u) == PressKind::SHORT);
  left.press(0xffffff00u, true);
  assert(left.release(0x00000220u) == PressKind::LONG);
  assert(button_action_from_index(0) == ButtonAction::NONE);
  assert(button_action_from_index(1) == ButtonAction::BRIGHTNESS_DOWN);
  assert(button_action_from_index(2) == ButtonAction::BRIGHTNESS_UP);
  assert(button_action_from_index(3) == ButtonAction::NEXT_FACE);
  assert(button_action_from_index(4) == ButtonAction::PREVIOUS_FACE);
  assert(button_action_from_index(5) == ButtonAction::TOGGLE_NIGHT_MODE);
  assert(button_action_from_index(6) == ButtonAction::RETURN_DEFAULT);
  assert(button_action_from_index(7) == ButtonAction::DISMISS_NOTIFICATION);
  assert(button_action_from_index(8) == ButtonAction::REDRAW);
  assert(button_action_from_index(9) == ButtonAction::TOGGLE_FORMAT);
  assert(button_action_from_index(10) == ButtonAction::CLEAR_OVERRIDE);
  assert(button_action_from_index(11) == ButtonAction::NONE);
  assert(button_action_from_index(std::numeric_limits<size_t>::max()) == ButtonAction::NONE);
  assert(!valid_button_number(0) && !valid_button_number(4));
  assert(valid_button_number(1) && valid_button_number(2) && valid_button_number(3));
  assert(!valid_button_number(std::numeric_limits<int>::min()));
  assert(!valid_button_number(std::numeric_limits<int>::max()));
}
