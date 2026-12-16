# Build the OrbDeck hardware

OrbDeck uses the original five-display Info Orbs hardware by [Brett / brettdottech and contributors](https://github.com/brettdottech/info-orbs). You do not need a redesigned PCB to use OrbDeck firmware.

## PCB files and schematics

The original manufacturing and editable design files are stored directly in this repository. You can download them without depending on the upstream repository.

| File | Purpose |
| --- | --- |
| [Main PCB Gerbers.zip](info-orbs/Main%20PCB/Gerbers.zip) | Manufacturing files for ordering the main circuit board |
| [Main PCB schematic](info-orbs/Main%20PCB/info_orbs.kicad_sch) | Electrical connections |
| [Main PCB KiCad project](info-orbs/Main%20PCB/info_orbs.kicad_pro) | Open and edit the original design in KiCad |
| [Main PCB layout](info-orbs/Main%20PCB/info_orbs.kicad_pcb) | Board layout |
| [ESP32 symbol](info-orbs/Main%20PCB/ESP32-DEVKITC-32D.kicad_sym) | Original custom KiCad symbol |
| [PCB dimensions](info-orbs/PCB_Dimensions_.webp) | Original board dimensions |
| [Original wiring diagram](info-orbs/Wiring%20Diagram.png) | Archived illustration; use the corrected 3.3 V button wiring below |
| [Stand Gerbers.zip](info-orbs/Stand/Gerbers.zip) | Manufacturing files for the original stand PCB |
| [Stand KiCad project](info-orbs/Stand/StandOrbs.kicad_pro) | Editable stand design |
| [Stand PCB layout](info-orbs/Stand/StandOrbs.kicad_pcb) | Stand board layout |
| [Stand schematic](info-orbs/Stand/StandOrbs.kicad_sch) | Original stand schematic |

For manufacturing, download the relevant Gerber ZIP using GitHub's download control. For editing, download the entire project folder, including its matching schematic, layout and custom symbol. The Gerbers are original, not newly generated or electrically certified. Reproduction with current KiCad versions has not been validated.

## Compatible parts

- Classic ESP32 DevKitC or original-compatible board with 4 MB flash; no PSRAM required.
- Five GC9A01 round 240 × 240 SPI display modules.
- Three pushbuttons, compatible connectors and the remaining parts specified by the original PCB design.

Check board pinout, footprints, component values and display module supply-voltage requirements against the schematic and the actual modules before ordering or soldering. This is not a verified complete bill of materials. The original assembly video is linked from the upstream project; the local design files and pin map below remain available independently.

## Wiring (normal orientation)

If using the original PCB, follow its schematic and component markings. If wiring by hand, use the same connections. All five displays share MOSI, clock, DC and reset; each display has a separate chip select.

| Function | ESP32 GPIO |
| --- | ---: |
| SPI MOSI / SDA | 17 |
| SPI clock / SCLK | 23 |
| Shared DC | 19 |
| Shared active-low reset | 18 |
| Display 1 CS | 13 |
| Display 2 CS | 33 |
| Display 3 CS | 32 |
| Display 4 CS | 25 |
| Display 5 CS | 21 |
| Left button | 26 |
| Middle button | 27 |
| Right button | 14 |

Connect grounds together and use the supply voltage specified for your actual display modules. **Connect the buttons to 3.3 V, never 5 V.** The original PCB schematic uses 3.3 V for the buttons, despite the upstream README's 5 V instruction. ESP32 GPIO inputs are not 5 V tolerant. Disconnect power before changing wiring.

Once assembled, continue with the [firmware installation guide](../docs/device-builder.md). Use the native ESPHome Display Test to check all five displays.

## Original design and licensing

Original source: [brettdottech/info-orbs, pinned hardware revision](https://github.com/brettdottech/info-orbs/tree/f51d49aea68df3f6b7256d2e73ed31d5a5175df2/PCBFiles%2BSchematics). All eleven files from the original PCBFiles+Schematics directory are preserved locally and match the upstream Git blob hashes at that revision. The original [AGPL-3.0 license](info-orbs/LICENSE.txt) is preserved verbatim (also identical to the repository's root LICENSE). No ownership of the original design is claimed.

The [original wiring illustration](info-orbs/Wiring%20Diagram.png) is preserved unchanged for reference. Always use the local PCB schematic and corrected pin map above for button wiring, not the upstream README's 5 V button instructions.

## Technical notes for contributors

Five GC9A01 displays; no MISO. The original source uses 27 MHz SPI. 10, 20 and 40 MHz passed initial test-pattern checks on one unit; 40 MHz is the default with configurable fallback. No separately wired backlight control is shown. Dimming scales pixel colors in software, not backlight PWM. Buttons are active high with internal pull-downs. Shared reset must be performed once and all CS lines deselected before initialization; use per-panel software commands afterward.
