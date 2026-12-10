# Clock artwork sources

- `nixie/` and `nixie-hd/`: the two AI-generated OrbDeck artwork sets prepared for this project in December 2026, 12 PNGs each (0–9, colon_on, colon_off). Include the exact previously tested PNGs, not the original Info Orbs JPEGs. Distributed with the OrbDeck project under its root license to the extent rights are available. Keep the editable source PNGs alongside the firmware generator.
- `vfd/`: AI-generated VFD artwork selected in December 2026, twelve 240 × 240 PNGs cropped and aligned from the approved borderless, reflection-free contact sheet. Distributed under the project root license to the extent rights are available. No third-party reference photograph is included.
- `vfd-matrix/`: twelve AI-generated 240 × 240 source PNGs, cropped from the approved borderless cyan matrix contact sheet in December 2026. Distributed under the project root license to the extent rights are available.
- Original Info Orbs JPEGs were removed from the default build in beta 13; they were never committed. Older revisions retain their historical build behavior.

Normal Device Builder firmware builds generate indexed, tiled LZ4 artwork locally, using Pillow already provided by ESPHome and the bundled pure Python raw LZ4 encoder. No upstream artwork download or cache is required in beta 13. No separate image conversion utility, packages or secrets are required. The firmware runs without network access to the artwork source.

All four PNG sets are tracked. Do not commit old `nixie-local/` caches or `clock_assets_generated.h`. 
