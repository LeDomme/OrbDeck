#!/usr/bin/env python3
"""Build a local, monochrome icon catalog from the pinned MDI 7.4.47 font.

Input files are fonts/materialdesignicons-webfont.ttf and
css/materialdesignicons.css from MaterialDesign-Webfont commit
57b567a448bd579892174cd47c47f9e187ea56c6. No downloads or runtime SVG parsing.
"""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import re

from PIL import Image, ImageDraw, ImageFont

FONT_SHA256 = "61e8aba5a4e981fe22cf7c8e8bcdbea00476e75c62c37f01bf7ee33361d68428"
CSS_SHA256 = "cd66a937a12b4368031fb980d57346803260c6cfa5e737bbad526aed2c5cda0e"
SIZE = 24
SUPERSAMPLE = 8


def verified(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected upstream hash for {path.name}")
    return data


def generate(font_path, css_path):
    verified(font_path, FONT_SHA256)
    css = verified(css_path, CSS_SHA256).decode("utf-8")
    # Use upstream CSS canonical names rather than TrueType postscript names,
    # because a small number of distinct icons share the latter.
    names = {name: int(code, 16) for name, code in re.findall(
        r'\.mdi-([a-z0-9-]+)::?before\s*\{\s*content:\s*"\\([A-Fa-f0-9]+)"', css)}
    # The CSS-only blank pseudo-icon is intentionally represented by None in OrbDeck.
    assert names.pop("blank") == 0xF68C
    assert len(names) == len(set(names.values())) == 7447
    font = ImageFont.truetype(str(font_path), SIZE * SUPERSAMPLE)
    result = {}
    for name, code in sorted(names.items()):
        image = Image.new("L", (SIZE * SUPERSAMPLE,) * 2)
        ImageDraw.Draw(image).text((0, 0), chr(code), font=font, fill=255)
        image = image.resize((SIZE, SIZE), Image.Resampling.BOX)
        pixels = image.tobytes()
        mask = bytes(sum((pixels[i + bit] >= 128) << (7 - bit) for bit in range(8))
                     for i in range(0, SIZE * SIZE, 8))
        if not any(mask):
            raise ValueError(f"Empty raster for {name}")
        result[f"mdi:{name}"] = base64.b64encode(mask).decode("ascii")
    return json.dumps(result, sort_keys=True, separators=(",", ":")).encode("ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path)
    parser.add_argument("css", type=Path)
    parser.add_argument("output", type=Path, nargs="?", default=Path("custom_components/orbdeck/mdi_catalog.json.gz"))
    args = parser.parse_args()
    data = generate(args.font, args.css)
    args.output.write_bytes(gzip.compress(data, compresslevel=9, mtime=0))
    print(f"{len(json.loads(data))} icons; {len(data)} bytes JSON; {args.output.stat().st_size} bytes gzip")


if __name__ == "__main__":
    main()
