"""Pure formatting helpers for the bounded firmware pixel font."""

import math
import unicodedata

ALLOWED = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,%/+-!?:°ÄÖÜßµ²³₂")


def pixel_text(value, limit, fallback="", *, suffix=""):
    """Map text to supported glyphs, then truncate by glyph count."""
    text = unicodedata.normalize("NFC", str(value)).strip()
    out = []
    for char in text:
        if char == "…" and suffix:
            out.extend(suffix)
            continue
        if char in ("µ", "μ"):
            char = "µ"
        elif char == "ß":
            pass
        else:
            char = char.upper()
        for glyph in char:
            out.append(glyph if glyph in ALLOWED else "?")
    rendered = "".join(out).strip()
    if suffix and len(rendered) > limit:
        return rendered[:max(0, limit - len(suffix))].rstrip() + suffix[:limit]
    return rendered[:limit].strip() or fallback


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


def multi_orb_chars(value, *, numeric=False, decimals=0, alignment="center"):
    """Five display cells; text centered, numbers right aligned without digit truncation."""
    if numeric:
        number = finite_number(value)
        if number is None:
            return None
        text = "OVFL"
        for precision in range(decimals, -1, -1):
            candidate = f"{number:.{precision}f}"
            if len(candidate) <= 5:
                text = candidate
                break
        return text.rjust(5)
    text = pixel_text(value, 5)
    if not text:
        return None
    left = 0 if alignment == "left" else 5 - len(text) if alignment == "right" else (5 - len(text)) // 2
    return " " * left + text + " " * (5 - left - len(text))


def percent(value, minimum, maximum):
    """Normalize a numerical sample to the firmware range."""
    if value <= minimum:
        return 0
    if value >= maximum:
        return 100
    return round(100 * ((value - minimum) / (maximum - minimum)))


def raw_history_samples(changes, start, end, count=32):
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
            samples.append(value)
    return samples if len(samples) >= 2 else []


def normalize_history(values, minimum, maximum, auto_scale=False):
    """Normalize graph samples, optionally fitting the observed value range."""
    if len(values) < 2:
        return []
    if auto_scale:
        low, high = min(values), max(values)
        span = high - low
        if span == 0:
            return [50] * len(values)
        if math.isfinite(span):
            # Leave five percent of the graph height above and below the curve.
            return [5 + round(90 * ((value - low) / span)) for value in values]
    return [percent(value, minimum, maximum) for value in values]


def history_samples(changes, start, end, minimum, maximum, count=32, auto_scale=False):
    """Resample and normalize historical states."""
    return normalize_history(
        raw_history_samples(changes, start, end, count),
        minimum, maximum, auto_scale,
    )


def split_span_graph(samples):
    """Resample one normalized curve to 31 points, sharing adjacent endpoints."""
    if len(samples) < 2:
        return []
    last = len(samples) - 1
    points = []
    for i in range(31):
        left, fraction = divmod(i * last, 30)
        right = min(left + 1, last)
        points.append((samples[left] * (30 - fraction) + samples[right] * fraction + 15) // 30)
    return [points[i:i + 7] for i in range(0, 30, 6)]


def single_orb_text(value):
    """Collapse whitespace and bound a single orb message to 32 glyphs."""
    if value is None:
        return ""
    return pixel_text(" ".join(str(value).split()), 32, suffix="…")
