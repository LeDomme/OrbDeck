"""Bounded shared daily forecast cache for device delivery and designer preview."""
import asyncio
from collections import OrderedDict
from datetime import datetime, timedelta
import logging
import time
from zoneinfo import ZoneInfo

from .formatting import finite_number
from .const import WEATHER_PERIODS as PERIODS

FORECAST_LABELS = {"today": "TODAY", "tomorrow": "TOMORROW", "day_after": "DAY +2"}
CACHE_KEY = "orbdeck.daily_forecasts"
CACHE_SECONDS = 600
RETRY_SECONDS = 60
MAX_CACHE_ENTITIES = 32
MAX_REQUESTS = 5
_LOGGER = logging.getLogger(__name__)


def normalize_daily(rows, timezone, unit, today):
    """Select at most three local calendar dates, never use list position."""
    result = {}
    if not isinstance(rows, list):
        return result
    targets = {today + timedelta(days=i) for i in range(3)}
    for row in rows[:64]:
        if not isinstance(row, dict):
            continue
        stamp = row.get("datetime")
        if not isinstance(stamp, str):
            continue
        try:
            dt = datetime.fromisoformat(stamp)
            day = (dt.astimezone(timezone) if dt.tzinfo else dt).date()
        except (ValueError, OverflowError):
            continue
        if day not in targets or day.isoformat() in result:
            continue
        value = row.get("temperature")
        condition = row.get("condition")
        if (isinstance(value, bool) or finite_number(value) is None
                or not isinstance(condition, str) or not condition
                or condition in ("unknown", "unavailable")):
            continue
        result[day.isoformat()] = {"state": condition,
                                   "attributes": {"temperature": float(value), "temperature_unit": unit}}
    return result


class DailyForecastCache:
    def __init__(self):
        self.entries = OrderedDict()
        self.pending = {}

    async def _fetch(self, hass, entity, key, timezone, unit, today):
        result = {}
        try:
            response = await asyncio.wait_for(
                hass.services.async_call("weather", "get_forecasts", {"type": "daily"},
                                         target={"entity_id": entity}, blocking=True,
                                         return_response=True),
                timeout=4,
            )
            data = response.get(entity, {}) if isinstance(response, dict) else {}
            result = normalize_daily(data.get("forecast"), timezone, unit, today) if isinstance(data, dict) else {}
        except Exception as err:
            # Provider failures must not break scene rotation or the heartbeat.
            # Provider errors can contain private URLs or request credentials.
            _LOGGER.debug("OrbDeck daily forecast unavailable for %s (%s)", entity, type(err).__name__)
        finally:
            self.pending.pop(key, None)
        self.entries[key] = (time.monotonic() + (CACHE_SECONDS if result else RETRY_SECONDS), result)
        self.entries.move_to_end(key)
        while len(self.entries) > MAX_CACHE_ENTITIES:
            self.entries.popitem(last=False)
        return result

    async def get(self, hass, entity):
        state = hass.states.get(entity)
        if state is None or state.state in ("unknown", "unavailable"):
            return {}
        timezone = ZoneInfo(hass.config.time_zone)
        today = datetime.now(timezone).date()
        unit = state.attributes.get("temperature_unit") or ""
        key = (entity, str(timezone), str(unit), today)
        entry = self.entries.get(key)
        if entry is not None and time.monotonic() < entry[0]:
            self.entries.move_to_end(key)
            rows = entry[1]
        else:
            task = self.pending.get(key)
            if task is None:
                if len(self.pending) >= MAX_REQUESTS:
                    return {}
                task = asyncio.create_task(self._fetch(hass, entity, key, timezone, unit, today))
                self.pending[key] = task
            rows = await asyncio.shield(task)
        return {period: rows[(today + timedelta(days=i)).isoformat()]
                for i, period in enumerate(PERIODS[1:])
                if (today + timedelta(days=i)).isoformat() in rows}


async def async_daily_forecast(hass, entity):
    """Return bounded forecast states keyed by today/tomorrow/day_after."""
    cache = hass.data.get(CACHE_KEY)
    if cache is None:
        cache = hass.data[CACHE_KEY] = DailyForecastCache()
    return await cache.get(hass, entity)
