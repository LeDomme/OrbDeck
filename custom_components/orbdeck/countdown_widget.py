"""HA-side countdown values using the existing bounded sensor renderer."""

from datetime import datetime, timezone
from math import ceil, isfinite
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .formatting import finite_number, pixel_text

COUNTDOWN_SOURCES = ("timer", "timestamp", "target", "duration")
COUNTDOWN_UNITS = {"seconds": 1, "minutes": 60, "hours": 3600, "days": 86400}
COUNTDOWN_FIELDS = frozenset(("countdown_source", "countdown_target", "countdown_unit"))
MAX_SECONDS = 999999 * 86400
_TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,6})?)?(?:Z|[+-][0-9]{2}:[0-9]{2})?")
_REMAINING = re.compile(r"(?:(\d{1,6}) days?, )?(\d{1,8}):([0-5]\d):([0-5]\d)(?:\.(\d{1,6}))?")
_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def parse_target(value):
    """Validate an ISO date and time; an offset is optional."""
    if not isinstance(value, str) or not _TIMESTAMP.fullmatch(value):
        return None
    try:
        # fromisoformat accepts normalized out-of-range offset minutes; reject them.
        offset = value[-6:]
        if offset[0] in "+-" and (int(offset[1:3]) > 23 or int(offset[4:]) > 59):
            return None
        return datetime.fromisoformat(value)
    except (ValueError, OverflowError):
        return None


def target_epoch(value, zone):
    """Naive dates use HA's zone; reject DST gaps and ambiguous local times."""
    dt = parse_target(value)
    if dt is None:
        return None
    try:
        if dt.tzinfo is not None:
            return dt.timestamp()
        tz = ZoneInfo(zone)
        candidates = set()
        for fold in (0, 1):
            aware = dt.replace(tzinfo=tz, fold=fold)
            if aware.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None) == dt:
                candidates.add(aware.timestamp())
        return next(iter(candidates)) if len(candidates) == 1 else None
    except (ValueError, TypeError, ZoneInfoNotFoundError, OverflowError, OSError):
        return None


def timer_remaining(value):
    """Parse HA's duration string, including days, without guessing."""
    match = _REMAINING.fullmatch(value) if isinstance(value, str) else None
    if not match:
        return None
    days, hours, minutes, seconds, fraction = match.groups()
    return (int(days or 0) * 86400 + int(hours) * 3600 + int(minutes) * 60 +
            int(seconds) + (float("0." + fraction) if fraction else 0))


def format_remaining(seconds):
    if seconds is None or not isfinite(seconds) or not 0 <= seconds <= MAX_SECONDS:
        return None
    if seconds == 0:
        return "DONE"
    value = ceil(seconds)
    if value < 86400:
        return f"{value // 3600:02d}:{value // 60 % 60:02d}:{value % 60:02d}"
    hours = ceil(seconds / 3600)
    if hours >= 1000 * 24:
        return f"{ceil(seconds / 86400)}D"
    return f"{hours // 24}D {hours % 24}H"


def countdown_fields(config, state, zone, now=None):
    """Resolve the current display from authoritative HA data only."""
    now = datetime.now(timezone.utc).timestamp() if now is None else now
    mode = config.get("countdown_source", "timer")
    label = pixel_text(config.get("label") or getattr(state, "name", "") or "COUNTDOWN", 10, "COUNTDOWN")
    unit = ""
    if mode == "target":
        target = target_epoch(config.get("countdown_target"), zone)
        remaining = max(0, target - now) if target is not None else None
    else:
        raw = getattr(state, "state", None)
        if not isinstance(raw, str) or raw in ("unknown", "unavailable"):
            return None
        if mode == "timer":
            attrs = state.attributes
            if raw == "idle":
                return {"label": label, "value": "IDLE", "unit": ""}
            if raw == "paused":
                remaining = timer_remaining(attrs.get("remaining"))
                unit = "PAUSED"
            elif raw == "active":
                target = target_epoch(attrs.get("finishes_at"), zone)
                remaining = max(0, target - now) if target is not None else None
            else:
                return None
        elif mode == "timestamp":
            target = target_epoch(raw, zone)
            remaining = max(0, target - now) if target is not None else None
        elif mode == "duration":
            value = finite_number(raw) if _DECIMAL.fullmatch(raw.strip()) else None
            factor = COUNTDOWN_UNITS.get(config.get("countdown_unit", "seconds"))
            remaining = value * factor if value is not None and factor is not None else None
        else:
            return None
    value = format_remaining(remaining)
    return {"label": label, "value": value, "unit": unit} if value is not None else None
