# Clock artwork sources

- `nixie/` and `nixie-hd/`: the two AI-generated OrbDeck artwork sets prepared for this project in December 2026, 12 PNGs each (0–9, colon_on, colon_off). Include the exact previously tested PNGs, not the original Info Orbs JPEGs. Distributed with the OrbDeck project under its root license to the extent rights are available. Keep the editable source PNGs alongside the firmware generator.
- `vfd/`: AI-generated VFD artwork selected in December 2026, twelve 240 × 240 PNGs cropped and aligned from the approved borderless, reflection-free contact sheet. Distributed under the project root license to the extent rights are available. No third-party reference photograph is included.
- `vfd-matrix/`: twelve AI-generated 240 × 240 source PNGs, cropped from the approved borderless cyan matrix contact sheet in December 2026. Distributed under the project root license to the extent rights are available.
- Original "Nixie Info Orb": fetched at build time from [brettdottech/info-orbs](https://github.com/brettdottech/info-orbs/tree/f51d49aea68df3f6b7256d2e73ed31d5a5175df2/images/ClockWidget/nixie.no-holes), revision `f51d49aea68df3f6b7256d2e73ed31d5a5175df2`. Each Git blob hash is checked. The upstream project is AGPL-3.0; individual image provenance has not been independently established, so this repository does not redistribute the original JPEGs or their derived arrays.

Normal Device Builder firmware builds generate indexed, tiled LZ4 artwork locally, using Pillow already provided by ESPHome and the bundled pure Python raw LZ4 encoder. Internet access to upstream is needed on the first artwork build per device; the verified cache is reused. No separate image conversion utility, packages or secrets are required. The firmware runs without network access to the artwork source.

Both PNG sets are tracked from revision `ad4232e`. Do not commit `nixie-local/` or `clock_assets_generated.h`. 
