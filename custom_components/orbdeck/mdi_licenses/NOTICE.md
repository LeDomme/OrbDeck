# Material Design Icons raster assets

The bundled `../mdi_catalog.json.gz` contains monochrome 24×24 pixel masks derived from **Material Design Icons (MDI) 7.4.47**, by the Pictogrammers community (including Google-derived Material Design artwork). The original TrueType webfont is distributed under Apache License 2.0; retain the upstream Pictogrammers Free License in UPSTREAM-LICENSE.txt and the full Apache License 2.0 in APACHE-2.0.txt.

Upstream repository: https://github.com/Templarian/MaterialDesign-Webfont/tree/57b567a448bd579892174cd47c47f9e187ea56c6 (tag v7.4.47).

Verified original inputs:

| File | Git blob SHA-1 | SHA-256 |
| --- | --- | --- |
| fonts/materialdesignicons-webfont.ttf | bba7dcf6c6e6a8352938d681a39aa4aead4f33ed | 61e8aba5a4e981fe22cf7c8e8bcdbea00476e75c62c37f01bf7ee33361d68428 |
| css/materialdesignicons.css | 27b29f57425453a2ef6c3d149708d1c180983b47 | cd66a937a12b4368031fb980d57346803260c6cfa5e737bbad526aed2c5cda0e |

Modifications by OrbDeck: render each named font glyph at 192×192, box-downsample to 24×24 and threshold at 50% coverage; encode rows in MSB-first bytes and compress a JSON catalog. The upstream CSS-only blank pseudo-icon is excluded. No original font, CSS or SVG files are shipped. This is not an official Pictogrammers product; icon names and trademarks identify the source. 7,447 named icons, generated with Pillow 13.0.0 / FreeType 2.14.3 using `tools/generate_mdi_catalog.py`. Catalog SHA-256: df45e19882e7c11dc7bcfa9f005d53fc175076092275452315d4db1617ff618d.

The original 12 OrbDeck sensor symbols are unchanged and are not part of this derived catalog.
