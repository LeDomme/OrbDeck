"""Format the single current/next event exposed by a HA calendar entity."""
from datetime import date, datetime
import re

from .formatting import pixel_text

START_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?")


def calendar_fields(state, timezone, label="", *, ellipsis=True):
    """Read only title/start; never send event description or location."""
    if state is None or state.state in ("unknown", "unavailable"):
        return None
    attrs = state.attributes
    raw = attrs.get("start_time")
    if not isinstance(raw, str) or not START_PATTERN.fullmatch(raw):
        return None
    all_day = attrs.get("all_day") is True or len(raw) == 10
    try:
        start = datetime.fromisoformat(raw)
        if not all_day and start.tzinfo is not None:
            start = start.astimezone(timezone)
    except (ValueError, OverflowError):
        return None
    return {
        "label": pixel_text(label.strip() or attrs.get("message") or "EVENT", 10, "EVENT",
                            suffix="…" if ellipsis else "..."),
        "value": "ALL DAY" if all_day else f"{start.hour:02d}:{start.minute:02d}",
        "unit": f"{start.day:02d}.{start.month:02d}.",
    }

# Extended calendar views share a bounded HA-side event query.
import asyncio
from collections import OrderedDict
from datetime import timedelta, time as wall_time
from math import ceil
import time
from zoneinfo import ZoneInfo

CALENDAR_VIEWS = ("next", "countdown", "agenda", "count")
CALENDAR_PERIODS = ("today", "tomorrow", "week")
PERIOD_LABELS = {"today": "TODAY", "tomorrow": "TOMORROW", "week": "NEXT 7D"}
CACHE_KEY = "orbdeck.calendar_events"
MAX_EVENTS = 256


def event_time(raw, timezone):
    if not isinstance(raw, str) or not START_PATTERN.fullmatch(raw):
        return None
    try:
        dt = datetime.fromisoformat(raw)
        return dt.astimezone(timezone) if dt.tzinfo else dt.replace(tzinfo=timezone)
    except (ValueError, OverflowError):
        return None


def countdown_fields(state, timezone, label="", now=None, *, ellipsis=True):
    fields = calendar_fields(state, timezone, label, ellipsis=ellipsis)
    if fields is None:
        return None
    raw = state.attributes["start_time"]
    now = now or datetime.now(timezone)
    if fields["value"] == "ALL DAY":
        # Like Next event, all-day dates float in the local calendar and
        # must not shift across midnight when a provider includes an offset.
        days = (date.fromisoformat(raw[:10]) - now.date()).days
        value = "TODAY" if days <= 0 else f"{days}D"
    else:
        start = event_time(raw, timezone)
        if start is None:
            return None
        minutes = ceil((start.timestamp() - now.timestamp()) / 60)
        if minutes <= 0:
            value = "NOW"
        elif minutes < 60:
            value = f"{minutes}M"
        elif minutes < 1440:
            value = f"{minutes//60}H {minutes%60}M"
        else:
            value = f"{minutes//1440}D {minutes//60%24}H"
    return {**fields, "value": pixel_text(value, 8, "--")}


def normalize_events(rows, timezone):
    """Use only the title and start/end; reject incomplete/oversized responses."""
    if not isinstance(rows, list) or len(rows) > MAX_EVENTS:
        return None
    result = []
    for row in rows:
        if not isinstance(row, dict):
            return None
        start = event_time(row.get("start"), timezone)
        end = event_time(row.get("end"), timezone)
        if start is None or end is None or end.timestamp() <= start.timestamp():
            return None
        result.append((start, end, len(row["start"]) == 10,
                       pixel_text(row.get("summary") or "EVENT", 10, "EVENT", suffix="…")))
    return sorted(result, key=lambda event: event[0].timestamp())


class CalendarCache:
    def __init__(self):
        self.entries = OrderedDict()
        self.pending = {}

    async def fetch(self, hass, entity, key, timezone, today):
        rows = None
        try:
            start = datetime.combine(today, wall_time.min, timezone)
            end = datetime.combine(today + timedelta(days=7), wall_time.min, timezone)
            response = await asyncio.wait_for(hass.services.async_call(
                "calendar", "get_events", {"start_date_time": start.isoformat(),
                                           "end_date_time": end.isoformat()},
                target={"entity_id": entity}, blocking=True, return_response=True), timeout=4)
            data = response.get(entity) if isinstance(response, dict) else None
            rows = normalize_events(data.get("events"), timezone) if isinstance(data, dict) else None
        except Exception:
            # Never log event titles, response bodies or provider credentials.
            pass
        finally:
            self.pending.pop(key, None)
        self.entries[key] = (time.monotonic() + (60 if rows is None else 300), rows)
        self.entries.move_to_end(key)
        while len(self.entries) > 32:
            self.entries.popitem(last=False)
        return rows

    async def get(self, hass, entity, timezone, today):
        state = hass.states.get(entity)
        if state is None or state.state in ("unknown", "unavailable"):
            return None
        key = (entity, str(timezone), today)
        entry = self.entries.get(key)
        if entry and time.monotonic() < entry[0]:
            self.entries.move_to_end(key)
            return entry[1]
        task = self.pending.get(key)
        if task is None:
            if len(self.pending) >= 5:
                return None
            task = asyncio.create_task(self.fetch(hass, entity, key, timezone, today))
            self.pending[key] = task
        return await asyncio.shield(task)


def period_events(rows, period, timezone, today):
    if rows is None:
        return None
    offset = 1 if period == "tomorrow" else 0
    start = datetime.combine(today + timedelta(days=offset), wall_time.min, timezone)
    end = datetime.combine(today + timedelta(days=7 if period == "week" else offset+1),
                           wall_time.min, timezone)
    return [event for event in rows if event[0].timestamp() < end.timestamp()
            and event[1].timestamp() > start.timestamp()]


def extended_fields(rows, view, period, timezone, now, label=""):
    events = period_events(rows, period, timezone, now.date())
    if events is None:
        return None
    heading = PERIOD_LABELS[period]
    if view == "count":
        return {"kind": "sensor", "label": heading, "value": str(len(events)),
                "unit": "EVENT" if len(events) == 1 else "EVENTS", "progress": -1}
    # Agenda shows ongoing/upcoming entries; event count includes the full period.
    events = [event for event in events if event[1].timestamp() > now.timestamp()]
    if not events:
        return {"kind": "sensor", "label": heading, "value": "FREE", "unit": "", "progress": -1}
    fields = []
    for start, end, all_day, title in events[:2]:
        stamp = ("ALL" if all_day else start.strftime("%H:%M"))
        if period == "week" and start.date() > now.date():
            stamp = start.strftime("%d.%m")
        title = pixel_text(label.strip() or title, 10, "EVENT", suffix="…")
        fields.append(stamp.ljust(5) + title.ljust(10))
    if len(fields) == 1:
        fields.append(" "*15)
    return {"kind": "agenda", "label": heading, "value": "".join(fields)+f"{min(99,max(0,len(events)-2)):02d}",
            "unit": "", "progress": -1}


async def async_calendar_view(hass, entity, view, period, label="", *, ellipsis=True):
    timezone = ZoneInfo(hass.config.time_zone)
    now = datetime.now(timezone)
    if view == "countdown":
        fields = countdown_fields(hass.states.get(entity), timezone, label, now, ellipsis=ellipsis)
        return {"kind": "sensor", **fields, "progress": -1} if fields else None
    cache = hass.data.get(CACHE_KEY)
    if cache is None:
        cache = hass.data[CACHE_KEY] = CalendarCache()
    rows = await cache.get(hass, entity, timezone, now.date())
    return extended_fields(rows, view, period, timezone, now, label)
