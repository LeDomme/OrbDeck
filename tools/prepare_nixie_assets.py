#!/usr/bin/env python3
"""Prepare original Info Orbs artwork locally, without committing it to OrbDeck."""
import hashlib
from pathlib import Path
from urllib.request import urlopen
from PIL import Image
from io import BytesIO

REV = "f51d49aea68df3f6b7256d2e73ed31d5a5175df2"
BASE = f"https://raw.githubusercontent.com/brettdottech/info-orbs/{REV}/images/ClockWidget/nixie.no-holes"
FILES = {
    "0": "9edb9ac181f824ac1d1cec25f28d6202e5dca081",
    "1": "7e1c767cd940cae08b02d023061bbb8fab010ef7",
    "2": "7dc839cc330edc4e9763b062a5ae9a49454c297e",
    "3": "7cca056aaca6cc6d49c761a5665c59c2fb40ed9b",
    "4": "6dbfc4059fd8d395ec172f2227a7d4db913ee889",
    "5": "17305baf930b31d0abc57d7b5250707910161f5c",
    "6": "df6006a45a05cc16c2f7a3a731e16d9c2e9e9fb2",
    "7": "554009ee8c64e46e66f3ece246cfba7c50ac4114",
    "8": "cb8b11b5eb1e2e0751f774817169773f0088ae9e",
    "9": "cab95a12d856b14e61cef43dfbbacf3601396289",
    "colon_on": "a4c04fc0bcc385913c57044ce55628113afba266",
    "colon_off": "87f1b7f03b9fb5526ef1c960b2d0eff2fd30bb17",
}
ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "assets" / "nixie-local"
OUT = ROOT / "firmware" / "clock_assets_generated.h"

def git_sha(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()

def array(name, values):
    return f"inline constexpr uint8_t {name}[] = {{\n" + "\n".join(
        "  " + ",".join(str(x) for x in values[i:i+32]) + ","
        for i in range(0, len(values), 32)
    ) + "\n};\n"

def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    parts = [
        '#pragma once\n#include <cstdint>\n#include "esphome/components/display/display.h"\n',
        "// Local conversion of original Info Orbs artwork, pinned revision " + REV + "\n",
        "// Do not redistribute without verifying artwork provenance and rights.\n",
        "namespace orbdeck {\n",
    ]
    for name, sha in FILES.items():
        path = CACHE / f"{name}.jpg"
        if path.exists():
            data = path.read_bytes()
        else:
            with urlopen(f"{BASE}/{name}.jpg", timeout=30) as response:
                data = response.read(1000000)
        if git_sha(data) != sha:
            raise RuntimeError(f"Git blob hash mismatch for {name}; remove invalid cache file if present")
        path.write_bytes(data)
        with Image.open(BytesIO(data)) as original:
            image = original.convert("RGB")
            if image.size != (240,240):
                raise ValueError(f"{name}: expected 240x240, got {image.size}")
            indexed = image.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
            palette = indexed.getpalette()
            palette = (palette + [0]*768)[:768]
            parts.append(array("pixels_"+name, indexed.tobytes()))
            parts.append(array("palette_"+name, palette))
        print(f"Prepared {name}.jpg")
    parts.append("inline constexpr const uint8_t *nixie_pixels[] = {" + ",".join("pixels_"+n for n in FILES) + "};\n")
    parts.append("inline constexpr const uint8_t *nixie_palette[] = {" + ",".join("palette_"+n for n in FILES) + "};\n")
    parts.append(r"""
// Native RGB565 block drawing outside Display::update() bypasses the
// per-display render slices in ESPHome 2026.11.0. All writes are synchronous.
// Interleave 8-line strips across dirty orbs, using one aligned DMA-capable
// internal buffer. Never read or modify the display's partial framebuffer.
inline void draw_nixie_group(esphome::display::Display *const panels[5],
                             const int glyphs[5], const bool dirty[5],
                             int brightness, bool handled[5]) {
  constexpr int WIDTH = 240, HEIGHT = 240, LINES = 8;
  alignas(4) static uint8_t tile[WIDTH * LINES * 2];
  static uint16_t colors[5][256];
  const uint8_t *pixels[5] = {};
  bool any = false;
  for (int slot = 0; slot < 5; ++slot) {
    if (!dirty[slot] || panels[slot]->is_failed()) continue;
    int glyph = glyphs[slot];
    if (glyph == 13) glyph = 11;
    if (glyph < 0 || glyph >= 12) continue;
    pixels[slot] = nixie_pixels[glyph];
    const auto *palette = nixie_palette[glyph];
    for (int i = 0; i < 256; ++i) {
      const unsigned r = palette[3*i] * brightness / 100;
      const unsigned g = palette[3*i+1] * brightness / 100;
      const unsigned b = palette[3*i+2] * brightness / 100;
      colors[slot][i] = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3);
    }
    handled[slot] = true;
    any = true;
  }
  if (!any) return;
  for (int y = 0; y < HEIGHT; y += LINES) {
    for (int slot = 0; slot < 5; ++slot) {
      if (!pixels[slot]) continue;
      const uint8_t *src = pixels[slot] + y * WIDTH;
      for (int i = 0; i < WIDTH * LINES; ++i) {
        const auto color = colors[slot][src[i]];
        tile[2*i] = color >> 8;
        tile[2*i+1] = color & 0xFF;
      }
      panels[slot]->draw_pixels_at(0, y, WIDTH, LINES, tile,
                                  esphome::display::COLOR_BITNESS_565, true);
    }
  }
}
}  // namespace orbdeck
""")
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text("".join(parts), encoding="utf-8")
    tmp.replace(OUT)
    print(f"Generated {OUT}; estimated artwork data: {12*(240*240+768)} bytes")

if __name__ == "__main__":
    main()
