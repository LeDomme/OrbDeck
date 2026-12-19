"""Daily forecast selection and shared cache tests without a live HA instance."""
import asyncio
from datetime import date
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

PACKAGE = "orbdeck_weather_test"
pkg = types.ModuleType(PACKAGE)
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/orbdeck")]
ha = types.ModuleType("homeassistant")
exc = types.ModuleType("homeassistant.exceptions")
exc.HomeAssistantError = type("HomeAssistantError", (Exception,), {})
with patch.dict(sys.modules, {PACKAGE: pkg, "homeassistant": ha, "homeassistant.exceptions": exc}):
    weather = importlib.import_module(PACKAGE + ".weather")


class WeatherTest(unittest.IsolatedAsyncioTestCase):
    def test_dates_and_missing_values(self):
        rows = [{"datetime": "2026-12-11T23:00:00+00:00", "condition": "rainy", "temperature": -2},
                {"datetime": "2026-12-11T10:00:00+00:00", "condition": "sunny", "temperature": 10},
                {"datetime": "2026-12-13", "condition": "cloudy", "temperature": None},
                {"datetime": "invalid", "condition": "cloudy", "temperature": 5}]
        out = weather.normalize_daily(rows, ZoneInfo("Europe/Berlin"), "°C", date(2026, 12, 11))
        self.assertEqual(set(out), {"2026-12-11", "2026-12-12"})
        self.assertEqual(out["2026-12-12"]["attributes"]["temperature"], -2)

    async def test_shared_cache(self):
        from datetime import datetime
        today = datetime.now(ZoneInfo("Europe/Berlin")).date().isoformat()
        call = AsyncMock(return_value={"weather.home": {"forecast": [
            {"datetime": today, "condition": "cloudy", "temperature": 8}]}})
        hass = types.SimpleNamespace(data={}, config=types.SimpleNamespace(time_zone="Europe/Berlin"),
            states=types.SimpleNamespace(get=lambda _: types.SimpleNamespace(state="sunny", attributes={"temperature_unit": "°C"})),
            services=types.SimpleNamespace(async_call=call))
        first, second = await asyncio.gather(weather.async_daily_forecast(hass, "weather.home"),
                                            weather.async_daily_forecast(hass, "weather.home"))
        self.assertEqual(first, second)
        self.assertEqual(first["today"]["state"], "cloudy")
        call.assert_awaited_once()
        self.assertEqual(await weather.async_daily_forecast(hass, "weather.home"), first)
        call.assert_awaited_once()


    async def test_provider_error_does_not_log_private_details(self):
        call = AsyncMock(side_effect=RuntimeError("private provider response fixture"))
        hass = types.SimpleNamespace(data={}, config=types.SimpleNamespace(time_zone="UTC"),
            states=types.SimpleNamespace(get=lambda _: types.SimpleNamespace(state="sunny", attributes={})),
            services=types.SimpleNamespace(async_call=call))
        with self.assertLogs(PACKAGE + ".weather", level="DEBUG") as logs:
            self.assertEqual(await weather.async_daily_forecast(hass, "weather.home"), {})
        self.assertIn("RuntimeError", " ".join(logs.output))
        self.assertNotIn("private provider response fixture", " ".join(logs.output))
