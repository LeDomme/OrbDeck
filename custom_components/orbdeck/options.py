"""Convert existing slot configurations to/from the single-page form."""

import math
import re
from .analog_widget import valid_timezone
from .countdown_widget import COUNTDOWN_SOURCES, COUNTDOWN_UNITS, parse_target
from .calendar_widget import CALENDAR_VIEWS, CALENDAR_PERIODS
from .date_widget import DATE_VIEWS

from .const import DEFAULT_GRAPH_MINUTES, GRAPH_PERIODS, KINDS, WEATHER_PERIODS, DATE_LANGUAGES, WIDGET_ICONS, MULTI_ORB_KINDS
from .styles import MAX_STYLE_RULES, get_style_rules
from .colors import normalize_color, rgb_array
from .formatting import pixel_text, single_orb_text
from .text_format import normalize_text_format, text_form_options
from .mdi_icons import valid_mdi_icon

EMPTY_MODES = ("no_data", "blank", "disabled", "custom")


def slot_form_values(config):
    """Prefill current rules, including old three-band and two-state formats."""
    base, rules = get_style_rules(config)
    kind = config.get("kind", "disabled")
    return {
        "kind": kind,
        "icon": config.get("icon", "none"),
        "weather_period": config.get("weather_period", "current"),
        "date_language": config.get("date_language", "auto"),
        "date_view": config.get("date_view", "full"),
        "calendar_view": config.get("calendar_view", "next"),
        "calendar_period": config.get("calendar_period", "today"),
        "clock_timezone": config.get("clock_timezone", "local"),
        "clock_seconds": config.get("clock_seconds", True),
        "empty_mode": config.get("empty_mode", "no_data"),
        "empty_text": config.get("empty_text", ""),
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
        **text_form_options(config),
        **({"countdown_source": config.get("countdown_source", "timer"),
            "countdown_target": config.get("countdown_target", ""),
            "countdown_unit": config.get("countdown_unit", "seconds")} if kind == "countdown" else {}),
    }


def normalize_slot(data):
    """Validate form data and return a flat runtime config, or a section error."""
    kind = data.get("kind", "disabled")
    if kind == "disabled":
        mode = data.get("empty_mode", "no_data")
        text = data.get("empty_text", "")
        if mode not in EMPTY_MODES or not isinstance(text, str) or len(text) > 8:
            return None, "invalid_empty_display"
        if mode == "custom" and not text.strip():
            return None, "invalid_empty_display"
        if mode == "no_data":
            return None, None
        return {"kind": "disabled", "empty_mode": mode,
                "empty_text": pixel_text(text, 8) if mode == "custom" else ""}, None
    if kind == "analog":
        zone = data.get("clock_timezone", "local")
        seconds = data.get("clock_seconds", True)
        label = data.get("label", "")
        if not valid_timezone(zone) or type(seconds) is not bool:
            return None, "invalid_analog_settings"
        if not isinstance(label, str) or len(label) > 10:
            return None, "invalid_widget_text"
        color = normalize_color(data.get("color", "teal"))
        if color is None:
            return None, "invalid_color"
        return {"kind": "analog", "clock_timezone": zone, "clock_seconds": seconds,
                "label": pixel_text(label, 10, ""), "color": color}, None
    if kind == "countdown":
        mode = data.get("countdown_source", "timer")
        entity = data.get("entity_id", "")
        target = data.get("countdown_target", "")
        unit = data.get("countdown_unit", "seconds")
        label = data.get("label", "")
        if (not isinstance(mode, str) or mode not in COUNTDOWN_SOURCES
                or not isinstance(unit, str) or unit not in COUNTDOWN_UNITS
                or not isinstance(target, str) or len(target) > 40):
            return None, "invalid_countdown_settings"
        if mode == "target":
            if parse_target(target) is None:
                return None, "invalid_countdown_target"
            entity = ""
        elif (not isinstance(entity, str) or len(entity) > 255
              or not re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]+", entity)
              or (mode == "timer" and not entity.startswith("timer."))):
            return None, "invalid_countdown_entity"
        color = normalize_color(data.get("color", "teal"))
        if color is None:
            return None, "invalid_color"
        if not isinstance(label, str) or len(label) > 10:
            return None, "invalid_widget_text"
        return {"kind": "countdown", "countdown_source": mode, "entity_id": entity,
                "countdown_target": target if mode == "target" else "",
                "countdown_unit": unit if mode == "duration" else "seconds",
                "label": pixel_text(label, 10), "color": color}, None
    if kind == "date":
        language = data.get("date_language", "auto")
        if language not in DATE_LANGUAGES:
            return None, "invalid_date_language"
        color = normalize_color(data.get("color", "teal"))
        if color is None:
            return None, "invalid_color"
        view = data.get("date_view", "full")
        if view not in DATE_VIEWS:
            return None, "invalid_calendar_view"
        return {"kind": "date", "date_language": language, "color": color,
                **({"date_view": view} if view != "full" else {})}, None
    if kind in ("span_text", "text"):
        entity = data.get("entity_id") or ""
        if not isinstance(entity, str) or (entity and (
                len(entity) > 255 or not re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]+", entity))):
            return None, "invalid_entity_id"
        label = data.get("label", "")
        if not isinstance(label, str) or (not entity and (
                not label.strip() or len(label) > 32)):
            return None, "invalid_multi_text"
        color = normalize_color(data.get("color", "teal"))
        if color is None:
            return None, "invalid_color"
        text_format = normalize_text_format(kind, data)
        if text_format is None:
            return None, "invalid_text_format"
        return {"kind": kind, "entity_id": entity, "label": "" if entity else (single_orb_text(label) if kind == "text" else pixel_text(label, 32)),
                "color": color, **text_format}, None
    if kind not in KINDS or not data.get("entity_id"):
        return None, "entity_required"
    if kind == "calendar":
        entity = data["entity_id"]
        if not isinstance(entity, str) or len(entity) > 255 or not re.fullmatch(r"calendar\.[a-z0-9_]+", entity):
            return None, "invalid_calendar_entity"
        color = normalize_color(data.get("color", "teal"))
        if color is None:
            return None, "invalid_color"
        label = data.get("label", "")
        if not isinstance(label, str) or len(label) > 10:
            return None, "invalid_calendar_label"
        view = data.get("calendar_view", "next")
        period = data.get("calendar_period", "today")
        if view not in CALENDAR_VIEWS or period not in CALENDAR_PERIODS:
            return None, "invalid_calendar_view"
        return {"kind": "calendar", "entity_id": entity, "color": color, "label": label,
                **({"calendar_view": view} if view != "next" else {}),
                **({"calendar_period": period} if view in ("agenda", "count") and period != "today" else {})}, None
    entity = data["entity_id"]
    valid_entity = isinstance(entity, str) and len(entity) <= 255 and re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]+", entity)
    if kind == "weather" and (not valid_entity or not entity.startswith("weather.")):
        return None, "invalid_weather_entity"
    if not valid_entity:
        return None, "invalid_entity_id"
    for field, limit in (("label", 10), ("unit", 7)):
        value = data.get(field, "")
        if not isinstance(value, str) or len(value) > limit:
            return None, "invalid_widget_text"
    icon = data.get("icon", "none")
    if kind == "sensor":
        # The native HA form has a separate icon selector; the Designer and
        # portable files store only the canonical icon name in "icon".
        if icon == "mdi":
            icon = data.get("mdi_icon")
        if not isinstance(icon, str) or (icon not in WIDGET_ICONS and not valid_mdi_icon(icon)):
            return None, "invalid_widget_icon"
    weather_period = data.get("weather_period", "current")
    if kind == "weather" and weather_period not in WEATHER_PERIODS:
        return None, "invalid_weather_period"
    try:
        minimum = float(data.get("minimum", 0.0))
        maximum = float(data.get("maximum", 100.0))
    except (ValueError, TypeError, OverflowError):
        return None, "invalid_range"
    auto = data.get("graph_auto_scale", True)
    minutes = data.get("graph_minutes", DEFAULT_GRAPH_MINUTES)
    if not isinstance(auto, bool) or isinstance(minutes, bool) or minutes not in GRAPH_PERIODS:
        return None, "invalid_graph_settings"
    if not math.isfinite(minimum) or not math.isfinite(maximum):
        return None, "invalid_range"
    if (kind in ("gauge", "progress", "span_progress") or (kind in ("graph", "span_graph") and not auto)) and (
        maximum <= minimum or not math.isfinite(maximum - minimum)
    ):
        return None, "invalid_range"

    try:
        decimals = float(data.get("decimals", 1))
    except (ValueError, TypeError, OverflowError):
        return None, "invalid_decimals"
    if not math.isfinite(decimals) or not decimals.is_integer() or not 0 <= decimals <= 4:
        return None, "invalid_decimals"

    base = normalize_color(data.get("color", "teal"))
    if base is None:
        return None, "invalid_color"
    rules = data.get("status_rules" if kind == "status" else "threshold_rules", [])
    if not isinstance(rules, list) or len(rules) > MAX_STYLE_RULES:
        return None, "too_many_rules"
    normalized = []
    seen = set()
    for rule in rules:
        if not isinstance(rule, dict) or (color := normalize_color(rule.get("color"))) is None:
            return None, "invalid_rule"
        if kind == "status":
            state = rule.get("state", "")
            text = rule.get("text", "")
            if not isinstance(state, str) or not isinstance(text, str):
                return None, "invalid_rule"
            state, text = state.strip(), text.strip()
            folded = state.casefold()
            if not folded or folded in seen or len(state) > 64 or len(text) > 8:
                return None, "invalid_status_states"
            if folded in ("unknown", "unavailable"):
                return None, "reserved_status"
            seen.add(folded)
            normalized.append({"state": state, "text": text, "color": color})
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
            normalized.append({"threshold": threshold, "color": color})
    if kind != "status":
        normalized.sort(key=lambda r: r["threshold"])
    return {
        "kind": kind,
        **({"icon": icon} if kind == "sensor" and icon != "none" else {}),
        **({"weather_period": weather_period} if kind == "weather" and weather_period != "current" else {}),
        "entity_id": data["entity_id"],
        "label": data.get("label", ""),
        "unit": "" if kind in ("span_progress", "span_text", "span_value") else data.get("unit", ""),
        "color": base,
        "decimals": 0 if kind == "span_progress" else int(decimals),
        "minimum": minimum,
        "maximum": maximum,
        "graph_auto_scale": auto,
        "graph_minutes": int(minutes),
        "style_rules": normalized,
    }, None


def native_form_values(config):
    """HA's color_rgb selector takes arrays; keep the persisted schema unchanged."""
    values = slot_form_values(config)
    if valid_mdi_icon(values["icon"]):
        values["mdi_icon"] = values["icon"]
        values["icon"] = "mdi"
    values["color"] = rgb_array(values["color"])
    for key in ("threshold_rules", "status_rules"):
        values[key] = [{**rule, "color": rgb_array(rule["color"])} for rule in values[key]]
    return values


def valid_spanning_scene(slots):
    """A spanning scene uses one identical configuration across all five slots."""
    if not any(cfg.get("kind") in MULTI_ORB_KINDS for cfg in slots.values()):
        return True
    first = slots.get("1")
    return (first is not None and first.get("kind") in MULTI_ORB_KINDS
            and set(slots) == {"1", "2", "3", "4", "5"}
            and all(cfg == first for cfg in slots.values()))
