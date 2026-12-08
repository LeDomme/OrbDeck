"""Pure formatting smoke tests; no HA installation required."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "orbdeck_formatting",
    Path(__file__).resolve().parents[1] / "custom_components/orbdeck/formatting.py"
)
fmt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fmt)


class FormattingTest(unittest.TestCase):
    def test_glyphs(self):
        self.assertEqual(fmt.pixel_text("Büro", 10), "BÜRO")
        self.assertEqual(fmt.pixel_text("µg/m³", 7), "µG/M³")
        self.assertEqual(fmt.pixel_text("CO₂", 10), "CO₂")
        self.assertEqual(fmt.pixel_text("A💡", 10), "A?")
        self.assertEqual(fmt.pixel_text("ABCDEFGHIJK", 10), "ABCDEFGHIJ")

    def test_numbers(self):
        self.assertEqual(fmt.pixel_value("21.5", 1), "21.5")
        # Use values away from a binary floating-point rounding tie.
        self.assertEqual(fmt.pixel_value("21.12346", 4), "21.1235")
        self.assertEqual(fmt.pixel_value("21.12344", 4), "21.1234")
        self.assertEqual(fmt.pixel_value("12345.1234", 4), "12345.12")
        self.assertEqual(fmt.pixel_value("online", 1), "ONLINE")
        self.assertIsNone(fmt.finite_number("nan"))
        self.assertLessEqual(len(fmt.pixel_value("123456789", 2)), 8)

    def test_range(self):
        self.assertEqual(fmt.percent(826, 0, 2000), 41)
        self.assertEqual(fmt.percent(-1, 0, 100), 0)
        self.assertEqual(fmt.percent(101, 0, 100), 100)


if __name__ == "__main__":
    unittest.main()
