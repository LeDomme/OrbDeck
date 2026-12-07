#!/usr/bin/env python3
"""Prepare original Info Orbs and optional Nixie HD artwork for local builds."""
import hashlib
from pathlib import Path
from urllib.request import urlopen
from PIL import Image
import lz4.block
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
HD = ROOT / "assets" / "nixie-hd"
OUT = ROOT / "firmware" / "clock_assets_generated.h"

def git_sha(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()

def array(name, values, ctype="uint8_t"):
    return f"inline constexpr {ctype} {name}[] = {{\n" + "\n".join(
        "  " + ",".join(str(x) for x in values[i:i+32]) + ","
        for i in range(0, len(values), 32)
    ) + "\n};\n"

TILE_PIXELS = 240 * 8

def encode_glyph(parts, name, image):
    image = image.convert("RGB")
    if image.size != (240, 240):
        raise ValueError(f"{name}: expected 240x240, got {image.size}")
    indexed = image.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    palette = (indexed.getpalette() + [0] * 768)[:768]
    pixels = indexed.tobytes()
    packed = bytearray()
    offsets = [0]
    for i in range(0, len(pixels), TILE_PIXELS):
        raw = pixels[i:i + TILE_PIXELS]
        chunk = lz4.block.compress(raw, store_size=False)
        if len(chunk) >= len(raw):
            chunk = raw
        else:
            assert lz4.block.decompress(chunk, uncompressed_size=len(raw)) == raw
        packed.extend(chunk)
        offsets.append(len(packed))
    if len(packed) > 65535:
        raise ValueError("Glyph offsets exceed uint16_t")
    parts.append(array("pixels_" + name, packed))
    parts.append(array("palette_" + name, palette))
    parts.append(array("offsets_" + name, offsets, "uint16_t"))
    return len(packed) + len(palette) + 2 * len(offsets)

def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    parts = [
        '#pragma once\n#include <cstdint>\n#include <cstring>\n#include "esphome/components/display/display.h"\n',
        "// Local conversion of original Info Orbs artwork, pinned revision " + REV + "\n",
        "// Do not redistribute original assets without verifying artwork provenance and rights.\n",
        "namespace orbdeck {\n",
        "struct NixieGlyph { const uint8_t *pixels; const uint8_t *palette; const uint16_t *offsets; };\n",
    ]
    total = 0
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
            total += encode_glyph(parts, "original_" + name, original)
        print(f"Prepared original {name}.jpg")
    hd_files = [HD / f"{name}.png" for name in FILES]
    has_hd = any(path.exists() for path in hd_files)
    if has_hd and not all(path.is_file() for path in hd_files):
        raise RuntimeError("Incomplete Nixie HD asset set; extract all twelve PNG files")
    if has_hd:
        for name, path in zip(FILES, hd_files):
            with Image.open(path) as image:
                total += encode_glyph(parts, "hd_" + name, image)
            print(f"Prepared HD {name}.png")
    else:
        print("No Nixie HD assets present; HD mode will use original graphics")
    for style in ["original"] + (["hd"] if has_hd else []):
        parts.append("inline constexpr NixieGlyph nixie_" + style + "[] = {" + ",".join(
            "{pixels_" + style + "_" + n + ",palette_" + style + "_" + n + ",offsets_" + style + "_" + n + "}"
            for n in FILES
        ) + "};\n")
    if not has_hd:
        parts.append("inline constexpr auto &nixie_hd = nixie_original;\n")
    parts.append(r"""
// Decode a bounded raw LZ4 block, or the uncompressed 1920-byte tile.
inline bool decode_nixie_tile(const uint8_t *src, size_t size, uint8_t *dst) {
  constexpr size_t N = 240 * 8;
  if (size == N) { std::memcpy(dst, src, N); return true; }
  size_t in = 0, out = 0;
  auto length = [&](size_t n, size_t &result) -> bool {
    result = n;
    if (n == 15) {
      uint8_t x;
      do {
        if (in >= size) return false;
        x = src[in++];
        result += x;
        if (result > N) return false;
      } while (x == 255);
    }
    return true;
  };
  while (in < size) {
    const uint8_t token = src[in++];
    size_t literals;
    if (!length(token >> 4, literals) || literals > size - in || literals > N - out) return false;
    std::memcpy(dst + out, src + in, literals);
    in += literals;
    out += literals;
    if (in == size) return out == N;
    if (size - in < 2) return false;
    const size_t offset = src[in] | (static_cast<size_t>(src[in+1]) << 8);
    in += 2;
    if (!offset || offset > out) return false;
    size_t match;
    if (!length(token & 15, match)) return false;
    match += 4;
    if (match > N - out) return false;
    for (size_t i = 0; i < match; ++i) {
      dst[out] = dst[out - offset];
      ++out;
    }
  }
  return out == N;
}

// Interleave 8-line strips across dirty orbs, using a shared aligned
// RGB565 tile, one indexed tile and five palette tables.
inline void draw_nixie_group(esphome::display::Display *const panels[5],
                             const int glyphs[5], const bool dirty[5],
                             int brightness, bool hd, bool handled[5]) {
  constexpr int WIDTH = 240, HEIGHT = 240, LINES = 8;
  alignas(4) static uint8_t tile[WIDTH * LINES * 2];
  static uint8_t indices[WIDTH * LINES];
  static uint16_t colors[5][256];
  const NixieGlyph *assets[5] = {};
  bool any = false;
  for (int slot = 0; slot < 5; ++slot) {
    if (!dirty[slot] || panels[slot]->is_failed()) continue;
    int glyph = glyphs[slot];
    if (glyph == 13) glyph = 11;
    if (glyph < 0 || glyph >= 12) continue;
    assets[slot] = hd ? &nixie_hd[glyph] : &nixie_original[glyph];
    const auto *palette = assets[slot]->palette;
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
    const int block = y / LINES;
    for (int slot = 0; slot < 5; ++slot) {
      const auto *asset = assets[slot];
      if (!asset) continue;
      const auto begin = asset->offsets[block];
      const auto size = asset->offsets[block+1] - begin;
      if (!decode_nixie_tile(asset->pixels + begin, size, indices)) {
        handled[slot] = false;
        assets[slot] = nullptr;
        continue;
      }
      for (int i = 0; i < WIDTH * LINES; ++i) {
        const auto color = colors[slot][indices[i]];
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
    print(f"Generated {OUT}; packed artwork data: {total} bytes (excluding pointers and alignment)")

if __name__ == "__main__":
    main()
