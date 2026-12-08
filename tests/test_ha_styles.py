"""Pure tests for optional style resolution."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "orbdeck_styles",
    Path(__file__).resolve().parents[1] / "custom_components/orbdeck/styles.py",
)
styles = importlib.util.module_from_spec(spec)
spec.loader.exec_module(styles)


class StyleTest(unittest.TestCase):
    def test_existing_config(self):
        self.assertEqual(styles.resolve_style({"kind": "sensor", "color": "teal"}, "1500", 1500), (None, "teal"))
        self.assertEqual(styles.resolve_style({"kind": "status", "color": "blue"}, "on", None), (None, "blue"))

    def test_thresholds(self):
        cfg = {"kind": "gauge", "color": "teal", "thresholds_enabled": True,
               "threshold_low": 1000, "threshold_high": 1500,
               "threshold_low_color": "green", "threshold_mid_color": "amber",
               "threshold_high_color": "red"}
        for value, expected in [(999.9, "green"), (1000, "amber"), (1499.9, "amber"), (1500, "red")]:
            self.assertEqual(styles.resolve_style(cfg, str(value), value), (None, expected))
        self.assertEqual(styles.resolve_style(cfg, "text", None), (None, "teal"))
        cfg["thresholds_enabled"] = False
        self.assertEqual(styles.resolve_style(cfg, "1500", 1500), (None, "teal"))

    def test_reversed_colors(self):
        cfg = {"kind": "progress", "color": "white", "thresholds_enabled": True,
               "threshold_low": 20, "threshold_high": 50,
               "threshold_low_color": "red", "threshold_mid_color": "amber",
               "threshold_high_color": "green"}
        self.assertEqual(styles.resolve_style(cfg, "10", 10), (None, "red"))
        self.assertEqual(styles.resolve_style(cfg, "75", 75), (None, "green"))

    def test_status(self):
        cfg = {"kind": "status", "color": "teal", "status_mapping": True,
               "status_on_state": "on", "status_on_text": "ONLINE", "status_on_color": "green",
               "status_off_state": "off", "status_off_text": "OFFLINE", "status_off_color": "red"}
        self.assertEqual(styles.resolve_style(cfg, "ON", None), ("ONLINE", "green"))
        self.assertEqual(styles.resolve_style(cfg, "off", None), ("OFFLINE", "red"))
        self.assertEqual(styles.resolve_style(cfg, "idle", None), (None, "teal"))
        cfg["status_on_text"] = ""
        self.assertEqual(styles.resolve_style(cfg, "on", None), (None, "green"))
        cfg["status_mapping"] = False
        self.assertEqual(styles.resolve_style(cfg, "off", None), (None, "teal"))

    def test_variable_rules(self):
        cfg = {"kind": "gauge", "color": "green", "style_rules": [
            {"threshold": 1500, "color": "red"},
            {"threshold": 1000, "color": "amber"},
        ]}
        self.assertEqual(styles.resolve_style(cfg, "999", 999), (None, "green"))
        self.assertEqual(styles.resolve_style(cfg, "1000", 1000), (None, "amber"))
        self.assertEqual(styles.resolve_style(cfg, "1500", 1500), (None, "red"))
        cfg["style_rules"] = [{"threshold": 10*i, "color": "blue" if i < 10 else "red"} for i in range(1, 11)]
        self.assertEqual(styles.resolve_style(cfg, "99", 99), (None, "blue"))
        self.assertEqual(styles.resolve_style(cfg, "100", 100), (None, "red"))
        cfg["style_rules"] = [{"threshold": 50, "color": "white"}]
        self.assertEqual(styles.resolve_style(cfg, "50", 50), (None, "white"))
        cfg["style_rules"] = []
        self.assertEqual(styles.resolve_style(cfg, "100", 100), (None, "green"))

    def test_variable_status(self):
        cfg = {"kind": "status", "color": "teal", "style_rules": [
            {"state": "printing", "text": "DRUCK", "color": "green"},
            {"state": "paused", "text": "PAUSE", "color": "amber"},
            {"state": "error", "text": "FEHLER", "color": "red"},
        ]}
        self.assertEqual(styles.resolve_style(cfg, "PRINTING", None), ("DRUCK", "green"))
        self.assertEqual(styles.resolve_style(cfg, "error", None), ("FEHLER", "red"))
        self.assertEqual(styles.resolve_style(cfg, "idle", None), (None, "teal"))

    def test_migration(self):
        old = {"kind": "gauge", "color": "teal", "thresholds_enabled": True,
               "threshold_low": 1000, "threshold_high": 1500,
               "threshold_low_color": "green", "threshold_mid_color": "amber",
               "threshold_high_color": "red"}
        base, rules = styles.get_style_rules(old)
        new = {"kind": "gauge", "color": base, "style_rules": rules}
        for number in [0, 1000, 1500, 2000]:
            self.assertEqual(styles.resolve_style(old, str(number), number),
                             styles.resolve_style(new, str(number), number))
        self.assertNotIn("style_rules", old)
        new["style_rules"] = []
        self.assertEqual(styles.resolve_style(new, "2000", 2000), (None, "green"))

    def test_validation(self):
        self.assertTrue(styles.valid_thresholds(-5, 0))
        self.assertFalse(styles.valid_thresholds(10, 10))
        self.assertFalse(styles.valid_thresholds(20, 10))
        self.assertFalse(styles.valid_thresholds(float("nan"), 10))
        self.assertFalse(styles.valid_thresholds(0, float("inf")))


if __name__ == "__main__":
    unittest.main()
