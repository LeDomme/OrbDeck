"""Verify lossless source-row geometry for both artwork block sizes."""
import importlib.util
from pathlib import Path
import sys
import unittest

try:
    import PIL
except ImportError:
    PIL = None

@unittest.skipIf(PIL is None, "Pillow required for artwork geometry")
class ArtworkBlockTest(unittest.TestCase):
    def test_strip_source_coordinates(self):
        path = Path(__file__).resolve().parents[1] / "firmware" / "orbdeck_components" / "orbdeck_nixie_assets"
        sys.path.insert(0, str(path))
        try:
            spec = importlib.util.spec_from_file_location("orbdeck_prepare", path / "prepare.py")
            prepare = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(prepare)
        finally:
            sys.path.remove(str(path))
        for source in (160, 240):
            for block_lines in (12, 24):
                capacity = source * (block_lines * source // 240 + (source != 240))
                for block_y in range(0, 240, block_lines):
                    first, last = prepare.tile_bounds(block_y, source, block_lines)
                    self.assertLessEqual((last - first) * source, capacity)
                    for y in range(block_y, block_y + block_lines):
                        row = y * source // 240
                        self.assertGreaterEqual(row, first)
                        self.assertLess(row, last)
                        if source == 160:
                            self.assertEqual(min(row + 1, last - 1), min(row + 1, source - 1))
