"""Test graph resampling without Home Assistant."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "orbdeck_formatting",
    Path(__file__).resolve().parents[1] / "custom_components/orbdeck/formatting.py",
)
fmt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fmt)


class HistoryTest(unittest.TestCase):
    def test_irregular_changes(self):
        self.assertEqual(fmt.history_samples([(0, "0"), (35, "50"), (75, "100")], 0, 100, 0, 100, 5),
                         [0, 0, 50, 100, 100])

    def test_no_fabricated_prehistory(self):
        self.assertEqual(fmt.history_samples([(50, "50")], 0, 100, 0, 100, 5), [50, 50, 50])

    def test_gap_resets_suffix(self):
        self.assertEqual(fmt.history_samples([(0, "10"), (30, "unknown"), (60, "70")], 0, 100, 0, 100, 5),
                         [70, 70])
        self.assertEqual(fmt.history_samples([(0, "10"), (90, "unavailable")], 0, 100, 0, 100, 5), [])

    def test_auto_scale(self):
        self.assertEqual(fmt.normalize_history([219, 220, 221], 0, 100, True), [5, 50, 95])
        self.assertEqual(fmt.normalize_history([219, 219], 0, 100, True), [50, 50])
        self.assertEqual(fmt.normalize_history([219, 220], 0, 100, False), [100, 100])
        self.assertEqual(fmt.normalize_history([219], 0, 100, True), [])

    def test_empty_and_clamped(self):
        self.assertEqual(fmt.history_samples([], 0, 100, 0, 100), [])
        self.assertEqual(fmt.history_samples([(0, "-10"), (50, "200")], 0, 100, 0, 100, 3), [0, 100, 100])


if __name__ == "__main__":
    unittest.main()
