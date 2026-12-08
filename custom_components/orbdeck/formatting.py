"""Pure formatting helpers for the bounded firmware pixel font."""

import math
import unicodedata

ALLOWED = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,%/+-!?:°ÄÖÜßµ²³₂")


def pixel_text(value, limit, fallback=""):
    """Map text to supported glyphs, then truncate by glyph count."""
    text = unicodedata.normalize("NFC", str(value)).strip()
    out = []
    for char in text:
        if char in ("µ", "μ"):
            char = "µ"
        elif char == "ß":
            pass
        else:
            char = char.upper()
        for glyph in char:
            out.append(glyph if glyph in ALLOWED else "?")
    return "".join(out)[:limit].strip() or fallback


def finite_number(value):
    """Return a finite float or None."""
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def pixel_value(value, decimals):
    """Keep numeric values readable without truncating significant digits."""
    number = finite_number(value)
    if number is None:
        return pixel_text(value, 8, "--")
    for precision in range(decimals, -1, -1):
        text = f"{number:.{precision}f}"
        if len(text) <= 8:
            return text
    for precision in range(2, -1, -1):
        text = f"{number:.{precision}E}"
        if len(text) <= 8:
            return text
    return "--"


def percent(value, minimum, maximum):
    """Normalize a numerical sample to the firmware range."""
    if value <= minimum:
        return 0
    if value >= maximum:
        return 100
    return round(100 * ((value - minimum) / (maximum - minimum)))


def history_samples(changes, start, end, minimum, maximum, count=32):
    """Sample the recorded step function at equally spaced timestamps.

    Keep only the contiguous known suffix; never fill missing prehistory or
    bridge an explicitly unknown/unavailable interval.
    """
    if count < 2 or end <= start:
        return []
    ordered = iter(sorted(changes, key=lambda row: row[0]))
    pending = next(ordered, None)
    value = None
    samples = []
    for i in range(count):
        at = start + (end - start) * i / (count - 1)
        while pending is not None and pending[0] <= at:
            value = finite_number(pending[1])
            if value is None:
                samples.clear()
            pending = next(ordered, None)
        if value is None:
            samples.clear()
        else:
            samples.append(percent(value, minimum, maximum))
    return samples if len(samples) >= 2 else []
