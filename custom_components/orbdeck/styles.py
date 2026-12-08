"""Resolve bounded, optional widget style rules, including legacy options."""

import math

MAX_STYLE_RULES = 10


def valid_thresholds(low, high):
    """Legacy threshold validation."""
    return math.isfinite(low) and math.isfinite(high) and low < high


def get_style_rules(config):
    """Return base color and rules; adapt 0.1.3 options without mutating them."""
    base = config.get("color", "teal")
    if "style_rules" in config:
        return base, config["style_rules"]
    if config.get("kind") == "status":
        if config.get("status_mapping", False):
            return base, [
                {
                    "state": config.get(f"status_{key}_state", key),
                    "text": config.get(f"status_{key}_text", ""),
                    "color": config.get(f"status_{key}_color", base),
                }
                for key in ("on", "off")
            ]
    elif config.get("thresholds_enabled", False):
        return config["threshold_low_color"], [
            {"threshold": config["threshold_low"], "color": config["threshold_mid_color"]},
            {"threshold": config["threshold_high"], "color": config["threshold_high_color"]},
        ]
    return base, []


def resolve_style(config, state, number):
    """Return display text (or None for normal formatting) and accent color.

    Numeric rules use the raw unrounded sensor value; highest matching
    threshold wins. Status rules compare raw HA states case-insensitively.
    """
    if config["kind"] != "status" and (number is None or not math.isfinite(number)):
        return None, config["color"]
    base, rules = get_style_rules(config)
    if config["kind"] == "status":
        for rule in rules:
            if state.casefold() == rule["state"].casefold():
                return rule.get("text") or None, rule["color"]
    elif number is not None and math.isfinite(number):
        for rule in sorted(rules, key=lambda rule: rule["threshold"]):
            if number >= rule["threshold"]:
                base = rule["color"]
            else:
                break
    return None, base
