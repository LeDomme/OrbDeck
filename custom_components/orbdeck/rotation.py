"""Validate persistent rotation playlists (runtime state is never persisted)."""

import math
import re

CLOCK_STEP = "__clock__"
MAX_STEPS = 40
MIN_DURATION = 5
MAX_DURATION = 3600
CONDITION_RETRY_SECONDS = 5
STATE_OPERATORS = frozenset(("eq", "ne"))
NUMBER_OPERATORS = frozenset(("gt", "gte", "lt", "lte"))
_ENTITY_ID = re.compile(r"[a-z0-9_]+\.[a-z0-9_]+")


def _finite(value):
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def normalize_condition(condition):
    """One bounded comparison; no templates, attributes or executable code."""
    if not isinstance(condition, dict) or set(condition) != {"entity_id", "operator", "value"}:
        return None
    entity, operator, value = (condition[key] for key in ("entity_id", "operator", "value"))
    if (not isinstance(entity, str) or len(entity) > 255 or
            not _ENTITY_ID.fullmatch(entity) or not isinstance(operator, str)):
        return None
    if operator in STATE_OPERATORS:
        if not isinstance(value, str) or not 1 <= len(value) <= 255:
            return None
    elif operator in NUMBER_OPERATORS:
        if type(value) not in (int, float):
            return None
        value = _finite(value)
        if value is None:
            return None
    else:
        return None
    return {"entity_id": entity, "operator": operator, "value": value}


def condition_matches(condition, state):
    """Unavailable, unknown, missing and nonnumeric state fail closed."""
    if not isinstance(state, str) or state in ("unknown", "unavailable"):
        return False
    checked = normalize_condition(condition)
    if checked is None:
        return False
    operator, value = checked["operator"], checked["value"]
    if operator == "eq":
        return state == value
    if operator == "ne":
        return state != value
    number = _finite(state)
    if number is None:
        return False
    if operator == "gt":
        return number > value
    if operator == "gte":
        return number >= value
    if operator == "lt":
        return number < value
    return number <= value


def next_matching_step(steps, start, get_state):
    """Inspect at most one full cycle, reading each condition entity once."""
    states = {}
    for offset in range(len(steps)):
        index = (start + offset) % len(steps)
        step = steps[index]
        if "condition" not in step:
            return index
        condition = step["condition"]
        if normalize_condition(condition) is None:
            continue
        entity = condition["entity_id"]
        if entity not in states:
            states[entity] = getattr(get_state(entity), "state", None)
        if condition_matches(condition, states[entity]):
            return index
    return None


def normalize_rotation(steps, scenes):
    """Return a playlist and error code; IDs remain stable across renames."""
    if not isinstance(steps, list) or len(steps) > MAX_STEPS:
        return [], "rotation_limit"
    result = []
    for step in steps:
        if not isinstance(step, dict):
            return [], "invalid_rotation_scene"
        scene_id = step.get("scene_id")
        if not isinstance(scene_id, str) or (scene_id != CLOCK_STEP and scene_id not in scenes):
            return [], "invalid_rotation_scene"
        duration = _finite(step.get("duration"))
        if duration is None or not duration.is_integer() or not MIN_DURATION <= duration <= MAX_DURATION:
            return [], "invalid_rotation_duration"
        normalized = {"scene_id": scene_id, "duration": int(duration)}
        if set(step) - {"scene_id", "duration", "condition"}:
            return [], "invalid_rotation_condition"
        if "condition" in step:
            condition = normalize_condition(step["condition"])
            if condition is None:
                return [], "invalid_rotation_condition"
            normalized["condition"] = condition
        result.append(normalized)
    return result, None


def load_rotation(options, scenes):
    """Discard references to deleted scenes; retain ordered duplicate steps."""
    steps = options.get("rotation", [])
    if not isinstance(steps, list):
        return []
    steps = [step for step in steps if isinstance(step, dict)
             and isinstance(step.get("scene_id"), str)
             and (step["scene_id"] == CLOCK_STEP or step["scene_id"] in scenes)]
    result, error = normalize_rotation(steps, scenes)
    return [] if error else result
