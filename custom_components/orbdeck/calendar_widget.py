"""Format the single current/next event exposed by a HA calendar entity."""
from datetime import datetime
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
    try:
        start = datetime.fromisoformat(raw)
    except ValueError:
        return None
    all_day = attrs.get("all_day") is True or len(raw) == 10
    if not all_day and start.tzinfo is not None:
        start = start.astimezone(timezone)
    return {
        "label": pixel_text(label.strip() or attrs.get("message") or "EVENT", 10, "EVENT",
                            suffix="…" if ellipsis else "..."),
        "value": "ALL DAY" if all_day else f"{start.hour:02d}:{start.minute:02d}",
        "unit": f"{start.day:02d}.{start.month:02d}.",
    }
