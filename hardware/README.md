# Original hardware profile

Source: [brettdottech/info-orbs](https://github.com/brettdottech/info-orbs), revision [f51d49aea68df3f6b7256d2e73ed31d5a5175df2](https://github.com/brettdottech/info-orbs/tree/f51d49aea68df3f6b7256d2e73ed31d5a5175df2/PCBFiles%2BSchematics).
Original design by Brett / brettdottech and contributors. Files in info-orbs/ are copied without changes; their Git blob hashes match the source. The large upstream [wiring illustration](https://github.com/brettdottech/info-orbs/blob/f51d49aea68df3f6b7256d2e73ed31d5a5175df2/PCBFiles%2BSchematics/Wiring%20Diagram.png) is linked rather than vendored. See root LICENSE and upstream notices.

## GPIO map (normal orientation)

| Function | GPIO |
|---|---:|
| SPI MOSI | 17 |
| SPI CLK | 23 |
| Shared DC | 19 |
| Shared active-low reset | 18 |
| CS 1 / 2 / 3 / 4 / 5 | 13 / 33 / 32 / 25 / 21 |
| Left / middle / right button | 26 / 27 / 14 |

Five GC9A01 240 x 240 displays; no MISO. The original source uses 27 MHz. 10, 20 and 40 MHz have passed initial test-pattern checks on one unit. 40 MHz is the preview default, with a configurable fallback. No separately wired backlight control is shown. Dimming is software color scaling, not backlight PWM. Buttons are active high with internal pull-down; the actual KiCad design connects them to 3.3 V. **Do not connect ESP32 GPIO inputs to 5 V**, despite the upstream README wiring note.

Target: classic ESP32 DevKitC / original compatible board, 4 MB flash assumed from upstream partitions; confirm on actual unit before flashing. No PSRAM required. Shared reset must be performed once and all CS lines deselected before init; use per-panel software commands afterward.

The upstream KiCad project uses custom footprints/symbols; reproducibility in current KiCad has not been validated. Gerbers are retained unchanged, not regenerated or electrically certified.
