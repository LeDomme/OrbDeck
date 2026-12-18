"""Standalone countdown validation and authoritative display semantics."""
from datetime import datetime, timezone
import importlib
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

PACKAGE = "orbdeck_countdown_test"
pkg = types.ModuleType(PACKAGE)
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/orbdeck")]
sys.modules[PACKAGE] = pkg
widget = importlib.import_module(PACKAGE + ".countdown_widget")
options = importlib.import_module(PACKAGE + ".options")
editor = importlib.import_module(PACKAGE + ".editor_data")

NOW = datetime(2026, 12, 18, 12, tzinfo=timezone.utc).timestamp()


def state(raw, **attributes):
    return types.SimpleNamespace(state=raw, name="Test timer", attributes=attributes)


def fields(mode, entity=None, **config):
    return widget.countdown_fields({"countdown_source": mode, **config}, entity,
                                   "Europe/Berlin", NOW)


class CountdownTest(unittest.TestCase):
    def test_timer_active_paused_idle_and_elapsed(self):
        active = state("active", finishes_at="2026-12-18T12:01:01+00:00")
        self.assertEqual(fields("timer", active), {"label": "TEST TIMER", "value": "00:01:01", "unit": ""})
        self.assertEqual(fields("timer", state("active", finishes_at="2026-12-18T11:59:59Z"))["value"], "DONE")
        paused = state("paused", remaining="0:02:30", finishes_at="2026-12-18T12:01:01Z")
        self.assertEqual(fields("timer", paused), {"label": "TEST TIMER", "value": "00:02:30", "unit": "PAUSED"})
        self.assertEqual(widget.countdown_fields({"countdown_source": "timer"}, paused, "UTC", NOW + 100)["value"], "00:02:30")
        self.assertEqual(fields("timer", state("idle"))["value"], "IDLE")
        resumed = state("active", finishes_at="2026-12-18T12:02:15Z")
        self.assertEqual(fields("timer", resumed)["value"], "00:02:15")
        for unavailable in (None, state("unknown"), state("unavailable"), state("active"),
                            state("paused", remaining="0:99:00"), state("other")):
            self.assertIsNone(fields("timer", unavailable))

    def test_timestamp_and_fixed_target_timezone(self):
        for value in ("2026-12-18T13:02:30", "2026-12-18 07:02:30-05:00", "2026-12-18T12:02:30Z"):
            self.assertEqual(fields("target", countdown_target=value)["value"], "00:02:30")
            self.assertEqual(fields("timestamp", state(value))["value"], "00:02:30")
        for invalid in ("2026-02-30T00:00:00", "2026-03-29T02:30:00", "2026-10-25T02:30:00",
                        "2026-12-18T24:00", "2026-12-18T00:00:00+00:99", "2026-12-18", "not a date"):
            with self.subTest(invalid=invalid):
                self.assertIsNone(fields("timestamp", state(invalid)))
        self.assertIsNotNone(widget.target_epoch("2026-10-25T02:30:00+02:00", "Europe/Berlin"))
        self.assertIsNotNone(widget.target_epoch("2026-10-25T02:30:00+01:00", "Europe/Berlin"))
        self.assertEqual(fields("target", countdown_target="2026-12-18T11:00:00Z")["value"], "DONE")

    def test_timestamp_ranges_checked_before_python_parser(self):
        # Newer Python accepts and normalizes ISO 24:00. Neither that nor
        # overflowing minutes/seconds/offsets should reach the parser.
        with patch.object(widget, "datetime", wraps=datetime) as parser:
            for value in ("2026-12-18T24:00", "2026-12-18T24:00:00Z",
                          "2026-12-18T00:60", "2026-12-18T00:00:60",
                          "2026-12-18T00:00+24:00", "2026-12-18T00:00-00:60"):
                with self.subTest(value=value):
                    self.assertIsNone(widget.parse_target(value))
            parser.fromisoformat.assert_not_called()
        self.assertIsNotNone(widget.parse_target("2024-02-29T23:59:59.999999-05:30"))
        self.assertIsNone(widget.parse_target("2026-02-29T23:59:59Z"))

    def test_duration_units_bounds_and_no_interpolation(self):
        for unit, raw, expected in (("seconds", "0.1", "00:00:01"), ("minutes", "1.5", "00:01:30"),
                                    ("hours", "2.5", "02:30:00"), ("days", "1.5", "1D 12H"), ("seconds", "0", "DONE")):
            self.assertEqual(fields("duration", state(raw), countdown_unit=unit)["value"], expected)
        for invalid in ("", "NaN", "inf", "unknown", "unavailable", "-1", "1_000", "0xff", "1e300"):
            self.assertIsNone(fields("duration", state(invalid)))
        for seconds, expected in [(86399, "23:59:59"), (86400, "1D 0H"), (999*86400+86399, "1000D"),
                                  (999999*86400, "999999D"), (1000000*86400, None)]:
            self.assertEqual(widget.format_remaining(seconds), expected)
        self.assertEqual(fields("timer", state("paused", remaining="2 days, 1:00:01"))["value"], "2D 2H")

    def test_slot_validation_and_scene_roundtrip(self):
        configs = [
            {"countdown_source": "timer", "entity_id": "timer.test"},
            {"countdown_source": "timestamp", "entity_id": "sensor.next"},
            {"countdown_source": "target", "countdown_target": "2027-01-01T00:00:00+01:00"},
            {"countdown_source": "duration", "entity_id": "sensor.remaining", "countdown_unit": "minutes"},
        ]
        for inp in configs:
            with self.subTest(inp=inp):
                cfg, error = options.normalize_slot({"kind": "countdown", **inp})
                self.assertIsNone(error)
                self.assertEqual(options.normalize_slot(options.slot_form_values(cfg)), (cfg, None))
        for inp in ({"countdown_source": "other"}, {"countdown_source": []},
                    {"countdown_source": "timer", "entity_id": "sensor.test"},
                    {"countdown_source": "target", "countdown_target": "2027-02-30T00:00"},
                    {"countdown_source": "duration", "entity_id": "sensor.remaining", "countdown_unit": "weeks"}):
            self.assertIsNotNone(options.normalize_slot({"kind": "countdown", **inp})[1])
        slots = {str(i): options.slot_form_values(options.normalize_slot({"kind": "countdown", **cfg})[0])
                 for i, cfg in enumerate(configs, 1)}
        slots["5"] = options.slot_form_values({})
        doc = {"format": "orbdeck.scene", "version": 2, "scene": {"name": "Countdowns", "slots": slots}}
        self.assertEqual(editor.import_scene_draft({}, json.dumps(doc))["slots"], slots)
        with self.assertRaises(ValueError):
            editor.import_scene_draft({}, json.dumps({**doc, "version": 1}))
        self.assertNotIn("countdown_source", slots["5"])


if __name__ == "__main__":
    unittest.main()
