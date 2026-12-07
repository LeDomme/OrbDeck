#pragma once

#include <driver/gpio.h>
#include <esp_heap_caps.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

namespace orbdeck {

// Called once at boot, before SPI/display setup. CS is active low.
// GPIO18 is exclusively owned by this helper; never pass it to the panels.
inline void prepare_displays() {
  constexpr gpio_num_t select_pins[] = {
      GPIO_NUM_13, GPIO_NUM_33, GPIO_NUM_32, GPIO_NUM_25, GPIO_NUM_21};
  for (const auto pin : select_pins) {
    gpio_set_level(pin, 1);
    gpio_set_direction(pin, GPIO_MODE_OUTPUT);
  }

  gpio_set_level(GPIO_NUM_18, 1);
  gpio_set_direction(GPIO_NUM_18, GPIO_MODE_OUTPUT);
  vTaskDelay(pdMS_TO_TICKS(20));
  gpio_set_level(GPIO_NUM_18, 0);
  vTaskDelay(pdMS_TO_TICKS(20));
  gpio_set_level(GPIO_NUM_18, 1);
  vTaskDelay(pdMS_TO_TICKS(150));
}

}  // namespace orbdeck
