#!/usr/bin/env python3
"""Prepare clock artwork at ESPHome code generation or for a local header."""
import argparse
import hashlib
from pathlib import Path
from urllib.request import urlopen
from PIL import Image
try:
    from .codec import compress_raw
except ImportError:  # standalone maintenance script
    from codec import compress_raw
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
ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "firmware" / "clock_assets_generated.h"

def git_sha(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()

def array(name, values, ctype="uint8_t"):
    return f"inline constexpr {ctype} {name}[] = {{\n" + "\n".join(
        "  " + ",".join(str(x) for x in values[i:i+32]) + ","
        for i in range(0, len(values), 32)
    ) + "\n};\n"

OUTPUT_SIZE = 240
TILE_LINES = 12

def encode_glyph(parts, name, image, source_size):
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
    for y in range(0, OUTPUT_SIZE, TILE_LINES):
        first = y * source_size // OUTPUT_SIZE
        last = min(source_size, (y + TILE_LINES - 1) * source_size // OUTPUT_SIZE
                   + 1 + (source_size != OUTPUT_SIZE))
        raw = pixels[first * source_size:last * source_size]
        chunk = compress_raw(raw)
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

def build_header(root=ROOT, cache=None, source_size=None, require_all=False):
    """Return generated C++ and exact packed byte count; never modify a Git checkout."""
    root = Path(root)
    cache = Path(cache) if cache is not None else root / "assets" / "nixie-local"
    optional = {}
    for style, directory in [("hd", root / "assets" / "nixie-hd"), ("glow", root / "assets" / "nixie"), ("vfd", root / "assets" / "vfd"), ("vfd_matrix", root / "assets" / "vfd-matrix")]:
        files = [directory / f"{name}.png" for name in FILES]
        if any(path.exists() for path in files):
            if not all(path.is_file() for path in files):
                raise RuntimeError(f"Incomplete {style} set: extract all twelve PNG files")
            optional[style] = files
    if require_all and not {"hd", "glow", "vfd", "vfd_matrix"}.issubset(optional):
        raise RuntimeError("The OrbDeck package is missing a generated Nixie or VFD PNG set. Use a complete package revision.")
    source_size = source_size or (160 if "glow" in optional else 240)
    print(f"Stored artwork: {source_size}x{source_size}; display output: 240x240")
    cache.mkdir(parents=True, exist_ok=True)
    parts = [
        '#pragma once\n#include <algorithm>\n#include <cstdint>\n#include <cstring>\n#include "esphome/components/display/display.h"\n',
        "// Local conversion of original Info Orbs artwork, pinned revision " + REV + "\n",
        "// Do not redistribute original assets without verifying artwork provenance and rights.\n",
        "namespace orbdeck {\n",
        f"inline constexpr int NIXIE_SOURCE_SIZE = {source_size};\n",
        "struct NixieGlyph { const uint8_t *pixels; const uint8_t *palette; const uint16_t *offsets; };\n",
    ]
    total = 0
    for name, sha in FILES.items():
        path = cache / f"{name}.jpg"
        if path.exists():
            data = path.read_bytes()
        else:
            with urlopen(f"{BASE}/{name}.jpg", timeout=30) as response:
                data = response.read(1000000)
        if git_sha(data) != sha:
            raise RuntimeError(f"Git blob hash mismatch for {name}; remove invalid cache file if present")
        if not path.exists():
            temporary = path.with_suffix(".tmp")
            temporary.write_bytes(data)
            temporary.replace(path)
        with Image.open(BytesIO(data)) as original:
            total += encode_glyph(parts, "original_" + name, original, source_size)
        print(f"Prepared original {name}.jpg")
    for style, files in optional.items():
        for name, path in zip(FILES, files):
            with Image.open(path) as image:
                total += encode_glyph(parts, style + "_" + name, image, source_size)
            print(f"Prepared {style} {name}.png")
    for style in ["original", *optional]:
        parts.append("inline constexpr NixieGlyph nixie_" + style + "[] = {" + ",".join(
            "{pixels_" + style + "_" + n + ",palette_" + style + "_" + n + ",offsets_" + style + "_" + n + "}"
            for n in FILES
        ) + "};\n")
    for style in ["hd", "glow"]:
        if style not in optional:
            print(f"No {style} assets; that face will use original graphics")
            parts.append(f"inline constexpr auto &nixie_{style} = nixie_original;\n")
    if "vfd" in optional:
        parts.append("#define ORBDECK_HAS_VFD_ARTWORK 1\n")
    if "vfd_matrix" in optional:
        parts.append("#define ORBDECK_HAS_VFD_MATRIX_ARTWORK 1\n")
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

// Interleave 12-line strips across dirty orbs, using a shared aligned
// RGB565 tile, one indexed tile and five palette tables.
inline void draw_nixie_group(esphome::display::Display *const panels[5],
                             const int glyphs[5], const bool dirty[5],
                             int brightness, int face, bool handled[5]) {
  constexpr int WIDTH = 240, HEIGHT = 240, LINES = 12;
  constexpr int S = NIXIE_SOURCE_SIZE;
  static_assert(S == 160 || S == 240);
  alignas(4) static uint8_t tile[WIDTH * LINES * 2];
  static uint8_t indices[S * (S == 160 ? 9 : LINES)];
  static uint16_t colors[5][256];
  const NixieGlyph *assets[5] = {};
  bool any = false;
  for (int slot = 0; slot < 5; ++slot) {
    if (!dirty[slot] || panels[slot]->is_failed()) continue;
    int glyph = glyphs[slot];
    if (glyph == 13 && face != 8 && face != 9) glyph = 11;
    if (glyph < 0 || glyph >= 12) continue;
#ifdef ORBDECK_HAS_VFD_MATRIX_ARTWORK
    if (face == 9) assets[slot] = &nixie_vfd_matrix[glyph];
    else
#endif
#ifdef ORBDECK_HAS_VFD_ARTWORK
    if (face == 8) assets[slot] = &nixie_vfd[glyph];
    else
#endif
    assets[slot] = face == 4 ? &nixie_glow[glyph] : face == 3 ? &nixie_hd[glyph] : &nixie_original[glyph];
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
      const int first = y * S / HEIGHT;
      const int last = std::min(S, (y + LINES - 1) * S / HEIGHT + 1 + (S != WIDTH));
      const size_t count = (last - first) * S;
      if (!decode_nixie_tile(asset->pixels + begin, size, indices, count)) {
        handled[slot] = false;
        assets[slot] = nullptr;
        continue;
      }
      if constexpr (S == WIDTH) {
        for (int i = 0; i < WIDTH * LINES; ++i) {
          const auto color = colors[slot][indices[i]];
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
}  // namespace orbdeck
""")
    return "".join(parts), total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset-size", choices=[160, 240], type=int,
                        help="Stored artwork size; defaults to 160 with new Nixie assets, otherwise 240")
    args = parser.parse_args()
    header, total = build_header(source_size=args.asset_size)
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(header, encoding="utf-8")
    tmp.replace(OUT)
    print(f"Generated {OUT}; packed artwork data: {total} bytes (excluding pointers and alignment)")


if __name__ == "__main__":
    main()
