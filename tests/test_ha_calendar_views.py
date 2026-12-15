"""Pure calendar date/agenda formatting and shared cache regression tests."""
import asyncio
from datetime import datetime, date
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

PACKAGE = "orbdeck_calendar_views_test"
pkg = types.ModuleType(PACKAGE)
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/orbdeck")]
sys.modules[PACKAGE] = pkg
cal = importlib.import_module(PACKAGE + ".calendar_widget")
month = importlib.import_module(PACKAGE + ".date_widget")
TZ = ZoneInfo("Europe/Berlin")
NOW = datetime(2026, 12, 15, 12, tzinfo=TZ)
ROWS = [
    {"start": "2026-12-15T09:00:00+01:00", "end": "2026-12-15T10:00:00+01:00", "summary": "Past"},
    {"start": "2026-12-15", "end": "2026-12-16", "summary": "All day"},
    {"start": "2026-12-15T15:30:00+01:00", "end": "2026-12-15T16:30:00+01:00", "summary": "Very long title"},
    {"start": "2026-12-16T08:00:00+01:00", "end": "2026-12-16T09:00:00+01:00", "summary": "Tomorrow"},
]


class CalendarViewsTest(unittest.TestCase):
    def test_month_leap_and_iso_week(self):
        self.assertEqual(month.month_fields(date(2026,12,15), "de"),
                         {"label":"DEZ 2026","value":"15/31","unit":"KW 51","progress":1})
        self.assertEqual(month.month_fields(date(2024,2,29))["value"],"29/29")
        self.assertEqual(month.month_fields(date(2021,1,1))["unit"],"W 53")
        self.assertEqual(month.month_fields(date(2026,8,31))["progress"],5)

    def test_agenda_count_and_empty(self):
        rows = cal.normalize_events(ROWS, TZ)
        count = cal.extended_fields(rows, "count", "today", TZ, NOW)
        self.assertEqual(count["value"],"3")
        agenda = cal.extended_fields(rows, "agenda", "today", TZ, NOW)
        self.assertEqual(len(agenda["value"]),32)
        self.assertEqual(agenda["value"][:5].strip(),"ALL")
        self.assertEqual(agenda["value"][15:20],"15:30")
        self.assertEqual(agenda["value"][-2:],"00")
        self.assertIn("…",agenda["value"])
        self.assertEqual(cal.extended_fields(rows, "count", "tomorrow", TZ, NOW)["value"],"1")
        self.assertEqual(cal.extended_fields(rows, "agenda", "week", TZ, NOW)["value"][-2:],"01")
        self.assertEqual(cal.extended_fields([], "agenda", "today", TZ, NOW)["value"],"FREE")
        self.assertEqual(cal.extended_fields([], "count", "today", TZ, NOW)["value"],"0")
        self.assertIsNone(cal.extended_fields(None, "count", "today", TZ, NOW))
        self.assertIsNone(cal.normalize_events([{"start":"bad"}],TZ))

    def test_countdown_timed_all_day_and_dst(self):
        state=types.SimpleNamespace(state="off",attributes={"start_time":"2026-12-15T15:30:00+01:00","message":"Appointment"})
        self.assertEqual(cal.countdown_fields(state,TZ,now=NOW)["value"],"3H 30M")
        state.attributes["start_time"]="2026-12-15"
        self.assertEqual(cal.countdown_fields(state,TZ,now=NOW)["value"],"TODAY")
        state.attributes["start_time"]="2026-12-17"
        self.assertEqual(cal.countdown_fields(state,TZ,now=NOW)["value"],"2D")
        state.attributes["start_time"]="2026-03-29T03:30:00+02:00"
        self.assertEqual(cal.countdown_fields(state,TZ,now=datetime(2026,3,29,1,30,tzinfo=TZ))["value"],"1H 0M")

    def test_countdown_preserves_explicit_all_day_date_with_offset(self):
        state = types.SimpleNamespace(state="off", attributes={
            "start_time": "2026-12-17T23:30:00Z", "all_day": True,
            "message": "All day"})
        self.assertEqual(cal.calendar_fields(state, TZ)["unit"], "17.12.")
        fields = cal.countdown_fields(state, TZ, now=NOW)
        self.assertEqual((fields["value"], fields["unit"]), ("2D", "17.12."))
        state.attributes["start_time"] = "2026-12-15T00:00:00+14:00"
        self.assertEqual(cal.countdown_fields(state, TZ, now=NOW)["value"], "TODAY")


class CacheTest(unittest.IsolatedAsyncioTestCase):
    async def test_shared_request_failure_and_recovery(self):
        state = types.SimpleNamespace(state="off")
        call=AsyncMock(return_value={"calendar.test":{"events":ROWS}})
        hass=types.SimpleNamespace(states=types.SimpleNamespace(get=lambda _:state),
                                   services=types.SimpleNamespace(async_call=call))
        cache=cal.CalendarCache()
        a,b=await asyncio.gather(cache.get(hass,"calendar.test",TZ,NOW.date()),
                                 cache.get(hass,"calendar.test",TZ,NOW.date()))
        self.assertEqual(a,b)
        call.assert_awaited_once()
        self.assertEqual(call.await_args.args[:2],("calendar","get_events"))
        cache.entries.clear()
        call.side_effect=RuntimeError()
        self.assertIsNone(await cache.get(hass,"calendar.test",TZ,NOW.date()))
        cache.entries.clear()
        call.side_effect=None
        self.assertEqual(await cache.get(hass,"calendar.test",TZ,NOW.date()),a)
