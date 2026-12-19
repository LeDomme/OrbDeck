"""Verify every shipped MDI name and mask, independent of HA or the network."""
import hashlib
import importlib.util
from pathlib import Path
import unittest

root = Path(__file__).resolve().parents[1] / "custom_components/orbdeck"
spec = importlib.util.spec_from_file_location("orbdeck_mdi_test", root / "mdi_icons.py")
mdi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mdi)


class MdiCatalogTest(unittest.TestCase):
    def test_pinned_catalog_integrity_and_all_masks(self):
        self.assertEqual(hashlib.sha256((root / "mdi_catalog.json.gz").read_bytes()).hexdigest(),
                         "df45e19882e7c11dc7bcfa9f005d53fc175076092275452315d4db1617ff618d")
        self.assertEqual(mdi.MDI_VERSION, "7.4.47")
        self.assertEqual(len(mdi._CATALOG), 7447)
        for name in mdi._CATALOG:
            self.assertTrue(mdi.valid_mdi_icon(name), name)
            mask = mdi.mdi_bitmap(name)
            self.assertEqual(len(mask), 72, name)
            self.assertTrue(any(mask), name)
            self.assertTrue(all(type(v) is int and 0 <= v <= 255 for v in mask), name)

    def test_sample_names_and_independent_masks(self):
        for name in ("mdi:thermometer", "mdi:molecule-co2", "mdi:printer-3d",
                     "mdi:home-assistant", "mdi:numeric-0", "mdi:circle-outline"):
            self.assertTrue(mdi.valid_mdi_icon(name), name)
        first = mdi.mdi_bitmap("mdi:thermometer")
        orig = list(first)
        first[0] ^= 255
        self.assertEqual(mdi.mdi_bitmap("mdi:thermometer"), orig)
        self.assertNotEqual(orig, mdi.mdi_bitmap("mdi:water-percent"))
        for invalid in (None, {}, [], "mdi:", "mdi:blank", "mdi:nonexistent-orbdeck-icon",
                        "mdi:../etc/passwd", "https://example.com/icon.svg", "mdi:A",
                        "mdi:" + "a" * 1000, "custom:thermometer"):
            self.assertFalse(mdi.valid_mdi_icon(invalid))
            self.assertIsNone(mdi.mdi_bitmap(invalid))
