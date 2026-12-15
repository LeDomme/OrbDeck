"""Calendar display formatting: local date, time and bounded privacy label."""
from datetime import date
import importlib
from pathlib import Path
import sys
import types
import unittest
from zoneinfo import ZoneInfo

PACKAGE = "orbdeck_calendar_test"
pkg = types.ModuleType(PACKAGE)
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/orbdeck")]
sys.modules[PACKAGE] = pkg
fields = importlib.import_module(PACKAGE + ".calendar_widget").calendar_fields


class CalendarTest(unittest.TestCase):
    def test_fields(self):
        tz = ZoneInfo("Europe/Berlin")
        state = types.SimpleNamespace(state="off", attributes={
            "message": "Appointment", "start_time": "2026-12-11T23:30:00Z"})
        self.assertEqual(fields(state, tz), {"label": "APPOINTME…", "value": "00:30", "unit": "12.12."})
        self.assertEqual(fields(state, tz, ellipsis=False)["label"], "APPOINT...")
        self.assertEqual(fields(state, tz, "   ")["label"], "APPOINTME…")
        state.attributes["message"] = "1234567890"
        self.assertEqual(fields(state, tz)["label"], "1234567890")
        state.attributes["message"] = "123456789  more"
        self.assertEqual(fields(state, tz)["label"], "123456789…")
        state.attributes["start_time"] = "2026-12-11"
        self.assertEqual(fields(state, tz, "PRIVATE"), {"label": "PRIVATE", "value": "ALL DAY", "unit": "11.12."})
        state.attributes["start_time"] = "2026-02-30"
        self.assertIsNone(fields(state, tz))
        # An offset near the representable datetime boundary must not crash rendering.
        state.attributes["start_time"] = "0001-01-01T00:00:00+14:00"
        self.assertIsNone(fields(state, tz))
        state.state = "unavailable"
        self.assertIsNone(fields(state, tz))
