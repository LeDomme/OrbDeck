"""Convert existing slot configurations to/from the single-page form."""

import math

from .const import COLORS, DEFAULT_GRAPH_MINUTES, GRAPH_PERIODS, KINDS
from .styles import MAX_STYLE_RULES, get_style_rules


def slot_form_values(config):
    """Prefill current rules, including old three-band and two-state formats."""
    base, rules = get_style_rules(config)
    kind = config.get("kind", "disabled")
    return {
        "kind": kind,
        "entity_id": config.get("entity_id", ""),
        "label": config.get("label", ""),
        "unit": config.get("unit", ""),
        "color": base,
        "decimals": config.get("decimals", 1),
        "minimum": config.get("minimum", 0.0),
        "maximum": config.get("maximum", 100.0),
        "graph_auto_scale": config.get("graph_auto_scale", True),
        "graph_minutes": config.get("graph_minutes", DEFAULT_GRAPH_MINUTES),
        "threshold_rules": [dict(r) for r in rules] if kind != "status" else [],
        "status_rules": [dict(r) for r in rules] if kind == "status" else [],
    }


def normalize_slot(data):
    """Validate form data and return a flat runtime config, or a section error."""
    kind = data.get("kind", "disabled")
    if kind == "disabled":
        return None, None
    if kind not in KINDS or not data.get("entity_id"):
        return None, "entity_required"
    try:
        minimum = float(data.get("minimum", 0.0))
        maximum = float(data.get("maximum", 100.0))
    except (ValueError, TypeError, OverflowError):
        return None, "invalid_range"
    auto = data.get("graph_auto_scale", True)
    if not math.isfinite(minimum) or not math.isfinite(maximum):
        return None, "invalid_range"
    if (kind in ("gauge", "progress") or (kind == "graph" and not auto)) and (
        maximum <= minimum or not math.isfinite(maximum - minimum)
    ):
        return None, "invalid_range"

    try:
        decimals = float(data.get("decimals", 1))
    except (ValueError, TypeError, OverflowError):
        return None, "invalid_decimals"
    if not math.isfinite(decimals) or not decimals.is_integer() or not 0 <= decimals <= 4:
        return None, "invalid_decimals"

    rules = data.get("status_rules" if kind == "status" else "threshold_rules", [])
    if not isinstance(rules, list) or len(rules) > MAX_STYLE_RULES:
        return None, "too_many_rules"
    normalized = []
    seen = set()
    for rule in rules:
        if not isinstance(rule, dict) or rule.get("color") not in COLORS:
            return None, "invalid_rule"
        if kind == "status":
            state = rule.get("state", "").strip()
            folded = state.casefold()
            text = rule.get("text", "").strip()
            if not folded or folded in seen or len(state) > 64 or len(text) > 8:
                return None, "invalid_status_states"
            if folded in ("unknown", "unavailable"):
                return None, "reserved_status"
            seen.add(folded)
            normalized.append({"state": state, "text": text, "color": rule["color"]})
        else:
            try:
                threshold = float(rule["threshold"])
            except (KeyError, ValueError, TypeError, OverflowError):
                return None, "invalid_thresholds"
            if not math.isfinite(threshold):
                return None, "invalid_thresholds"
            if threshold in seen:
                return None, "duplicate_threshold"
            seen.add(threshold)
            normalized.append({"threshold": threshold, "color": rule["color"]})
    if kind != "status":
        normalized.sort(key=lambda r: r["threshold"])
    return {
        "kind": kind,
        "entity_id": data["entity_id"],
        "label": data.get("label", ""),
        "unit": data.get("unit", ""),
        "color": data.get("color", "teal"),
        "decimals": int(decimals),
        "minimum": minimum,
        "maximum": maximum,
        "graph_auto_scale": auto,
        "graph_minutes": data.get("graph_minutes", DEFAULT_GRAPH_MINUTES),
        "style_rules": normalized,
    }, None
