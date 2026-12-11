#!/usr/bin/env python3
"""Prepare clock artwork at ESPHome code generation or for a local header."""
import argparse
from pathlib import Path
from PIL import Image
try:
    from .codec import compress_raw, compress_baseline
except ImportError:  # standalone maintenance script
    from codec import compress_raw, compress_baseline

FILES = tuple(str(i) for i in range(10)) + ("colon_on", "colon_off")
ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "firmware" / "clock_assets_generated.h"

def array(name, values, ctype="uint8_t"):
    return f"inline constexpr {ctype} {name}[] = {{\n" + "\n".join(
        "  " + ",".join(str(x) for x in values[i:i+32]) + ","
        for i in range(0, len(values), 32)
    ) + "\n};\n"

OUTPUT_SIZE = 240
STRIP_LINES = 12
TILE_LINES = 24


def tile_bounds(y, source_size, tile_lines):
    first = y * source_size // OUTPUT_SIZE
    last = min(source_size, (y + tile_lines - 1) * source_size // OUTPUT_SIZE
               + 1 + (source_size != OUTPUT_SIZE))
    return first, last

def encode_glyph(parts, name, image, source_size, compressor=compress_raw, tile_lines=TILE_LINES):
    image = image.convert("RGB")
    if image.size != (240, 240):
        raise ValueError(f"{name}: expected 240x240, got {image.size}")
    if source_size != OUTPUT_SIZE:
        image = image.resize((source_size, source_size), Image.Resampling.LANCZOS)
    indexed = image.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    palette = (indexed.getpalette() + [0] * 768)[:768]
    pixels = indexed.tobytes()
    packed = bytearray()
    offsets = [0]
    for y in range(0, OUTPUT_SIZE, tile_lines):
        first, last = tile_bounds(y, source_size, tile_lines)
        raw = pixels[first * source_size:last * source_size]
        chunk = compressor(raw)
        if len(chunk) >= len(raw):
            chunk = raw
        packed.extend(chunk)
        offsets.append(len(packed))
    if len(packed) > 65535:
        raise ValueError("Glyph offsets exceed uint16_t")
    parts.append(array("pixels_" + name, packed))
    parts.append(array("palette_" + name, palette))
    parts.append(array("offsets_" + name, offsets, "uint16_t"))
    return len(packed) + len(palette) + 2 * len(offsets)

def build_header(root=ROOT, source_size=None, require_all=False, compressor=compress_raw,
                 tile_lines=TILE_LINES):
    """Return generated C++ and exact packed byte count; never modify a Git checkout."""
    if tile_lines not in (12, 24):
        raise ValueError("Artwork tile height must be 12 or 24 output lines")
    root = Path(root)
    optional = {}
    for style, directory in [("hd", root / "assets" / "nixie-hd"), ("glow", root / "assets" / "nixie"), ("vfd", root / "assets" / "vfd"), ("retro_led", root / "assets" / "retro-led")]:
        files = [directory / f"{name}.png" for name in FILES]
        if any(path.exists() for path in files):
            if not all(path.is_file() for path in files):
                raise RuntimeError(f"Incomplete {style} set: extract all twelve PNG files")
            optional[style] = files
    if require_all and not {"hd", "glow", "vfd", "retro_led"}.issubset(optional):
        raise RuntimeError("The OrbDeck package is missing a generated clock PNG set. Use a complete package revision.")
    source_size = source_size or (160 if "glow" in optional else 240)
    print(f"Stored artwork: {source_size}x{source_size}; display output: 240x240")
    parts = [
        '#pragma once\n#include <algorithm>\n#include <cstdint>\n#include <cstring>\n#include "esphome/components/display/display.h"\n',
        "// Generated from project-owned clock artwork; no upstream JPEGs.\n",
        "namespace orbdeck {\n",
        f"inline constexpr int NIXIE_SOURCE_SIZE = {source_size};\n",
        f"inline constexpr int NIXIE_TILE_LINES = {tile_lines};\n",
        "struct NixieGlyph { const uint8_t *pixels; const uint8_t *palette; const uint16_t *offsets; };\n",
    ]
    total = 0
    for style, files in optional.items():
        for name, path in zip(FILES, files):
            with Image.open(path) as image:
                total += encode_glyph(parts, style + "_" + name, image, source_size, compressor, tile_lines)
            print(f"Prepared {style} {name}.png")
    for style in optional:
        parts.append("inline constexpr NixieGlyph nixie_" + style + "[] = {" + ",".join(
            "{pixels_" + style + "_" + n + ",palette_" + style + "_" + n + ",offsets_" + style + "_" + n + "}"
            for n in FILES
        ) + "};\n")
    for style in ["hd", "glow"]:
        if style in optional:
            parts.append(f"#define ORBDECK_HAS_NIXIE_{style.upper()}_ARTWORK 1\n")
        else:
            print(f"No {style} assets; that face will use procedural rendering")
    if "vfd" in optional:
        parts.append("#define ORBDECK_HAS_VFD_ARTWORK 1\n")
    if "retro_led" in optional:
        parts.append("#define ORBDECK_HAS_RETRO_LED_ARTWORK 1\n")
    parts.append(r"""
// Decode a bounded raw LZ4 block, or an uncompressed source tile.
inline bool decode_nixie_tile(const uint8_t *src, size_t size, uint8_t *dst, size_t N) {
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

// Blend two RGB565 colors using an integer weight in thirds.
// Channel-wise interpolation avoids cross-channel carries.
inline uint16_t mix_nixie565(uint16_t a, uint16_t b, unsigned w) {
  if (!w || a == b) return a;
  const unsigned v = 3 - w;
  const unsigned r = (((a >> 11) * v + (b >> 11) * w + 1) / 3);
  const unsigned g = ((((a >> 5) & 63) * v + ((b >> 5) & 63) * w + 1) / 3);
  const unsigned blue = (((a & 31) * v + (b & 31) * w + 1) / 3);
  return (r << 11) | (g << 5) | blue;
}

// Decode a larger indexed block per orb, but keep the same 12-line SPI
// transfers and shared RGB565 buffer. Interleave blocks across dirty orbs.
inline void draw_nixie_group(esphome::display::Display *const panels[5],
                             const int glyphs[5], const bool dirty[5],
                             int brightness, int face, bool handled[5]) {
  constexpr int WIDTH = 240, HEIGHT = 240, LINES = 12;
  constexpr int S = NIXIE_SOURCE_SIZE, BLOCK_LINES = NIXIE_TILE_LINES;
  static_assert(S == 160 || S == 240);
  static_assert(BLOCK_LINES % LINES == 0 && HEIGHT % BLOCK_LINES == 0);
  alignas(4) static uint8_t tile[WIDTH * LINES * 2];
  static uint8_t indices[S * (BLOCK_LINES * S / HEIGHT + (S != WIDTH))];
  static uint16_t colors[5][256];
  const NixieGlyph *assets[5] = {};
  bool any = false;
  for (int slot = 0; slot < 5; ++slot) {
    if (!dirty[slot] || panels[slot]->is_failed()) continue;
    int glyph = glyphs[slot];
    if (glyph == 13 && face != 8 && face != 10) glyph = 11;
    if (glyph < 0 || glyph >= 12) continue;
#ifdef ORBDECK_HAS_NIXIE_HD_ARTWORK
    if (face == 3) assets[slot] = &nixie_hd[glyph];
#endif
#ifdef ORBDECK_HAS_NIXIE_GLOW_ARTWORK
    if (face == 4) assets[slot] = &nixie_glow[glyph];
#endif
#ifdef ORBDECK_HAS_VFD_ARTWORK
    if (face == 8) assets[slot] = &nixie_vfd[glyph];
#endif
#ifdef ORBDECK_HAS_RETRO_LED_ARTWORK
    if (face == 10) assets[slot] = &nixie_retro_led[glyph];
#endif
    if (!assets[slot]) continue;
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
  for (int block_y = 0; block_y < HEIGHT; block_y += BLOCK_LINES) {
    const int block = block_y / BLOCK_LINES;
    for (int slot = 0; slot < 5; ++slot) {
      const auto *asset = assets[slot];
      if (!asset) continue;
      const auto begin = asset->offsets[block];
      const auto size = asset->offsets[block+1] - begin;
      const int first = block_y * S / HEIGHT;
      const int last = std::min(S, (block_y + BLOCK_LINES - 1) * S / HEIGHT + 1 + (S != WIDTH));
      const size_t count = (last - first) * S;
      if (!decode_nixie_tile(asset->pixels + begin, size, indices, count)) {
        handled[slot] = false;
        assets[slot] = nullptr;
        continue;
      }
      for (int y = block_y; y < block_y + BLOCK_LINES; y += LINES) {
        if constexpr (S == WIDTH) {
          for (int i = 0; i < WIDTH * LINES; ++i) {
            const auto color = colors[slot][indices[(y - block_y) * S + i]];
            tile[2*i] = color >> 8;
            tile[2*i+1] = color & 0xFF;
          }
        } else {
          // 160 -> 240: bilinear interpolation, with one overlap row in each source tile.
          const auto *pal = colors[slot];
          for (int j = 0; j < LINES; ++j) {
            const int sy = (y + j) * 2 / 3 - first;
            const int sy1 = std::min(sy + 1, last - first - 1);
            const unsigned fy = (y + j) * 2 % 3;
            for (int x = 0; x < WIDTH; ++x) {
              const int sx = x * 2 / 3;
              const int sx1 = std::min(sx + 1, S - 1);
              const unsigned fx = x * 2 % 3;
              const auto upper = mix_nixie565(pal[indices[sy*S+sx]], pal[indices[sy*S+sx1]], fx);
              const auto lower = mix_nixie565(pal[indices[sy1*S+sx]], pal[indices[sy1*S+sx1]], fx);
              const auto color = mix_nixie565(upper, lower, fy);
              const int i = j * WIDTH + x;
              tile[2*i] = color >> 8;
              tile[2*i+1] = color & 0xFF;
            }
          }
        }
        panels[slot]->draw_pixels_at(0, y, WIDTH, LINES, tile,
                                    esphome::display::COLOR_BITNESS_565, true);
      }
    }
  }
}
}  // namespace orbdeck
""")
    return "".join(parts), total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset-size", choices=[160, 240], type=int,
                        help="Stored artwork size; defaults to 160 with new Nixie assets, otherwise 240")
    parser.add_argument("--compare-compression", action="store_true",
                        help="Compare stable and optimized packed bytes without writing a header")
    args = parser.parse_args()
    if args.compare_compression:
        _, baseline = build_header(source_size=args.asset_size or 160, require_all=True,
                                   compressor=compress_baseline, tile_lines=12)
        _, beta1 = build_header(source_size=args.asset_size or 160, require_all=True, tile_lines=12)
        _, optimized = build_header(source_size=args.asset_size or 160, require_all=True)
        saved = baseline - optimized
        print(f"Stable packed artwork:    {baseline:>9} bytes")
        print(f"Beta 1 (12-line blocks):  {beta1:>9} bytes")
        print(f"Beta 2 (24-line blocks):  {optimized:>9} bytes")
        print(f"Block size savings: {beta1 - optimized} bytes")
        print(f"Saved: {saved} bytes ({100 * saved / baseline:.2f}%)")
        return
    header, total = build_header(source_size=args.asset_size)
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(header, encoding="utf-8")
    tmp.replace(OUT)
    print(f"Generated {OUT}; packed artwork data: {total} bytes (excluding pointers and alignment)")


if __name__ == "__main__":
    main()
