#pragma once
#include "esphome/components/display/display.h"
namespace orbdeck {
inline void draw_nixie_group(esphome::display::Display *const[5], const int[5],
                             const bool[5], int, bool, bool[5]) {}
}  // namespace orbdeck
