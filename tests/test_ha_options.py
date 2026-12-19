"""Pure tests for the one-page options adapter, without importing HA."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest

root = Path(__file__).resolve().parents[1] / "custom_components/orbdeck"
package = types.ModuleType("orbdeck_options_test")
package.__path__ = [str(root)]
sys.modules[package.__name__] = package
from orbdeck_options_test.options import normalize_slot, slot_form_values


class OptionsTest(unittest.TestCase):
    def test_shared_validation(self):
        for kind in ("sensor", "gauge", "progress", "graph", "status", "large"):
            data = {"kind": kind, "entity_id": "sensor.test"}
            self.assertIsNone(normalize_slot(data)[1])
            for entity in ("a", "sensor.", "sensor.x y", 123, "sensor." + "a" * 250):
                self.assertEqual(normalize_slot({**data, "entity_id": entity})[1], "invalid_entity_id")
            self.assertEqual(normalize_slot({**data, "label": "12345678901"})[1], "invalid_widget_text")
            self.assertEqual(normalize_slot({**data, "unit": 12})[1], "invalid_widget_text")
        self.assertEqual(normalize_slot({"kind": "weather", "entity_id": "weather."})[1], "invalid_weather_entity")
        data = {"kind": "graph", "entity_id": "sensor.test"}
        self.assertEqual(normalize_slot({**data, "graph_minutes": 17})[1], "invalid_graph_settings")
        self.assertEqual(normalize_slot({**data, "graph_auto_scale": "false"})[1], "invalid_graph_settings")
        data = {"kind": "status", "entity_id": "binary_sensor.test",
                "status_rules": [{"state": 1, "color": "teal"}]}
        self.assertEqual(normalize_slot(data)[1], "invalid_rule")

    def test_large_value(self):
        config, error = normalize_slot({"kind": "large", "entity_id": "sensor.test", "color": "teal", "icon": "power"})
        self.assertIsNone(error)
        self.assertEqual(config["kind"], "large")
        self.assertNotIn("icon", config)

    def test_mdi_native_and_designer_form_roundtrip(self):
        from orbdeck_options_test.options import native_form_values
        data = {"kind": "sensor", "entity_id": "sensor.test", "icon": "mdi:molecule-co2"}
        cfg, error = normalize_slot(data)
        self.assertIsNone(error)
        self.assertEqual(cfg["icon"], "mdi:molecule-co2")
        self.assertEqual(slot_form_values(cfg)["icon"], cfg["icon"])
        native = native_form_values(cfg)
        self.assertEqual(native["icon"], "mdi")
        self.assertEqual(native["mdi_icon"], cfg["icon"])
        self.assertEqual(normalize_slot(native), (cfg, None))
        for value in ("mdi:", "mdi:no-such-orbdeck-icon", "mdi:../a", "custom:icon", [], None):
            self.assertEqual(normalize_slot({**data, "icon": value})[1], "invalid_widget_icon")
            self.assertEqual(normalize_slot({**data, "icon": "mdi", "mdi_icon": value})[1], "invalid_widget_icon")
        self.assertNotIn("icon", normalize_slot({**data, "kind": "large"})[0])
        self.assertEqual(normalize_slot({**native, "icon": "power"})[0]["icon"], "power")

    def test_sensor_icon(self):
        data = {"kind": "sensor", "entity_id": "sensor.test", "icon": "power"}
        config, error = normalize_slot(data)
        self.assertIsNone(error)
        self.assertEqual(config["icon"], "power")
        self.assertEqual(slot_form_values(config)["icon"], "power")
        self.assertEqual(normalize_slot({**data, "icon": "invalid"})[1], "invalid_widget_icon")
        self.assertNotIn("icon", normalize_slot({**data, "icon": "none"})[0])

    def test_calendar(self):
        data = {"kind": "calendar", "entity_id": "calendar.home", "color": "teal", "label": "PRIVATE"}
        config, error = normalize_slot(data)
        self.assertIsNone(error)
        self.assertEqual(config, data)
        self.assertEqual(normalize_slot({**data, "entity_id": "sensor.test"})[1], "invalid_calendar_entity")
        self.assertEqual(normalize_slot({**data, "label": "12345678901"})[1], "invalid_calendar_label")

    def test_date_no_entity(self):
        for language in ("auto", "en", "de"):
            config, error = normalize_slot({"kind": "date", "date_language": language, "color": "teal"})
            self.assertIsNone(error)
            self.assertEqual(config, {"kind": "date", "date_language": language, "color": "teal"})
            self.assertEqual(slot_form_values(config)["date_language"], language)
        self.assertEqual(normalize_slot({"kind": "date", "date_language": "xx"})[1], "invalid_date_language")

    def test_weather_period(self):
        data = {"kind": "weather", "entity_id": "weather.home"}
        config, error = normalize_slot(data)
        self.assertIsNone(error)
        self.assertEqual(slot_form_values(config)["weather_period"], "current")
        for period in ("today", "tomorrow", "day_after"):
            config, error = normalize_slot({**data, "weather_period": period})
            self.assertIsNone(error)
            self.assertEqual(slot_form_values(config)["weather_period"], period)
        self.assertEqual(normalize_slot({**data, "weather_period": "hourly"})[1], "invalid_weather_period")

    def test_roundtrip(self):
        old = {"kind": "gauge", "entity_id": "sensor.co2", "color": "teal",
               "minimum": 0, "maximum": 2000, "style_rules": [
                   {"threshold": 1000, "color": "amber"}, {"threshold": 1500, "color": "red"}
               ]}
        config, error = normalize_slot(slot_form_values(old))
        self.assertIsNone(error)
        for key in old:
            self.assertEqual(config[key], old[key])

    def test_legacy(self):
        old = {"kind": "sensor", "entity_id": "sensor.temp", "color": "teal",
               "thresholds_enabled": True, "threshold_low": 20, "threshold_high": 25,
               "threshold_low_color": "green", "threshold_mid_color": "amber", "threshold_high_color": "red"}
        config, error = normalize_slot(slot_form_values(old))
        self.assertIsNone(error)
        self.assertEqual(config["color"], "green")
        self.assertEqual(len(config["style_rules"]), 2)

    def test_validation(self):
        data = {"kind": "gauge", "entity_id": "sensor.co2", "minimum": 0, "maximum": 2000}
        self.assertEqual(normalize_slot({"kind": "disabled"}), (None, None))
        self.assertEqual(normalize_slot({"kind": "sensor"})[1], "entity_required")
        self.assertEqual(normalize_slot({**data, "maximum": 0})[1], "invalid_range")
        self.assertEqual(normalize_slot({**data, "threshold_rules": [{"threshold": i, "color": "green"} for i in range(11)]})[1], "too_many_rules")
        self.assertEqual(normalize_slot({**data, "threshold_rules": [{"threshold": 10, "color": "green"}]*2})[1], "duplicate_threshold")

    def test_rgb_colors(self):
        data = {"kind": "sensor", "entity_id": "sensor.test",
                "color": [255, 0, 128], "threshold_rules": [{"threshold": 10, "color": "#aabbcc"}]}
        config, error = normalize_slot(data)
        self.assertIsNone(error)
        self.assertEqual(config["color"], "#FF0080")
        self.assertEqual(config["style_rules"][0]["color"], "#AABBCC")
        for value in ("purple", "#123", [256, 0, 0], [1, 2]):
            self.assertEqual(normalize_slot({**data, "color": value})[1], "invalid_color")

    def test_empty_display(self):
        for mode in ("blank", "disabled", "custom"):
            config, error = normalize_slot({"kind": "disabled", "empty_mode": mode, "empty_text": "Pause"})
            self.assertIsNone(error)
            self.assertEqual(config["empty_mode"], mode)
            self.assertEqual(slot_form_values(config)["empty_mode"], mode)
        self.assertEqual(normalize_slot({"kind": "disabled", "empty_mode": "custom"})[1], "invalid_empty_display")

    def test_decimals(self):
        data = {"kind": "sensor", "entity_id": "sensor.temp"}
        for n in range(5):
            config, error = normalize_slot({**data, "decimals": float(n)})
            self.assertIsNone(error)
            self.assertEqual(config["decimals"], n)
            self.assertIsInstance(config["decimals"], int)
        for n in (-1, 5, 1.5, float("nan"), float("inf"), None):
            self.assertEqual(normalize_slot({**data, "decimals": n})[1], "invalid_decimals")

    def test_status(self):
        data = {"kind": "status", "entity_id": "binary_sensor.test", "color": "blue",
                "status_rules": [{"state": "on", "text": "ONLINE", "color": "green"}]}
        config, error = normalize_slot(data)
        self.assertIsNone(error)
        self.assertEqual(config["style_rules"], data["status_rules"])
        self.assertEqual(normalize_slot({**data, "status_rules": [{"state": "unknown", "color": "red"}]})[1], "reserved_status")


if __name__ == "__main__":
    unittest.main()
