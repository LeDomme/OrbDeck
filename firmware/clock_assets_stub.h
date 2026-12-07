#pragma once
#include "esphome/components/display/display.h"
namespace orbdeck {
inline bool draw_original_nixie(esphome::display::Display &, int, int) { return false; }
}  // namespace orbdeck
