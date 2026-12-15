"""Independent clock widget: HA supplies a bounded DST-aware UTC offset."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .formatting import pixel_text


def valid_timezone(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 128:
        return False
    if value == "local":
        return True
    try:
        ZoneInfo(value)
        return True
    except (ValueError, ZoneInfoNotFoundError, OSError):
        return False


def clock_payload(config, local_zone, now=None):
    zone = config.get("clock_timezone", "local")
    try:
        tz = ZoneInfo(local_zone if zone == "local" else zone)
        instant = datetime.now(timezone.utc) if now is None else now
        offset = instant.astimezone(tz).utcoffset()
        if offset is None:
            return None
        seconds = int(offset.total_seconds())
        if not -86400 <= seconds <= 86400:
            return None
    except (ValueError, ZoneInfoNotFoundError, OSError, TypeError):
        return None
    return {"label": pixel_text(config.get("label", ""), 10, "-"),
            "value": str(seconds), "unit": "",
            "progress": int(config.get("clock_seconds", True)),
            "color": config.get("color", "teal")}
