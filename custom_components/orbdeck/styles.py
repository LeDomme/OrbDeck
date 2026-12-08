"""Resolve optional per-widget color rules and status mappings."""

import math


def valid_thresholds(low, high):
    """Thresholds must be finite and strictly ordered."""
    return math.isfinite(low) and math.isfinite(high) and low < high


def resolve_style(config, state, number):
    """Return display text (or None for normal formatting) and accent color.

    Thresholds use the raw, unrounded value in the entity's native unit.
    Status mappings compare raw HA state strings, not translated UI labels.
    """
    base = config["color"]
    if config["kind"] == "status":
        if config.get("status_mapping", False):
            for key in ("on", "off"):
                if state.casefold() == config.get(f"status_{key}_state", key).casefold():
                    return (
                        config.get(f"status_{key}_text") or None,
                        config.get(f"status_{key}_color", base),
                    )
        return None, base
    if config.get("thresholds_enabled", False) and number is not None and math.isfinite(number):
        if number >= config["threshold_high"]:
            return None, config["threshold_high_color"]
        if number >= config["threshold_low"]:
            return None, config["threshold_mid_color"]
        return None, config["threshold_low_color"]
    return None, base
