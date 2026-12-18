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


def _entity_id(value):
    return isinstance(value, str) and len(value) <= 255 and _ENTITY_ID.fullmatch(value)


def _normalize_bound(bound):
    if not isinstance(bound, dict) or type(bound.get("inclusive")) is not bool:
        return None
    if set(bound) == {"value", "inclusive"} and type(bound["value"]) in (int, float):
        value = _finite(bound["value"])
        if value is not None:
            return {"value": value, "inclusive": bound["inclusive"]}
    elif set(bound) == {"entity_id", "inclusive"} and _entity_id(bound["entity_id"]):
        return {"entity_id": bound["entity_id"], "inclusive": bound["inclusive"]}
    return None


def normalize_condition(condition):
    """One bounded state or numeric condition; no templates or executable code."""
    if not isinstance(condition, dict):
        return None
    entity, operator = condition.get("entity_id"), condition.get("operator")
    if not _entity_id(entity) or not isinstance(operator, str):
        return None
    result = {"entity_id": entity, "operator": operator}
    optional = set()
    if "attribute" in condition:
        attribute = condition["attribute"]
        if not isinstance(attribute, str) or not 1 <= len(attribute) <= 255:
            return None
        result["attribute"] = attribute
        optional.add("attribute")
    keys = set(condition) - optional
    if operator == "range":
        bounds = keys - {"entity_id", "operator"}
        if not bounds or not bounds <= {"above", "below"}:
            return None
        for key in ("above", "below"):
            if key in bounds:
                bound = _normalize_bound(condition[key])
                if bound is None:
                    return None
                result[key] = bound
        above, below = result.get("above", {}), result.get("below", {})
        if "value" in above and "value" in below:
            if above["value"] > below["value"] or (
                above["value"] == below["value"] and not (above["inclusive"] and below["inclusive"])
            ):
                return None
        return result
    if keys != {"entity_id", "operator", "value"}:
        return None
    value = condition["value"]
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
    result["value"] = value
    return result


def condition_entity_ids(condition):
    """All entity references, including dynamic numeric limits."""
    yield condition["entity_id"]
    for key in ("above", "below"):
        if "entity_id" in condition.get(key, {}):
            yield condition[key]["entity_id"]


def _state_value(state, attribute=None):
    if isinstance(state, str):
        raw = state
    else:
        raw = getattr(state, "state", None)
    if not isinstance(raw, str) or raw in ("unknown", "unavailable"):
        return None
    if attribute is None:
        return raw
    value = getattr(state, "attributes", {}).get(attribute)
    if type(value) not in (str, int, float, bool) or (
        isinstance(value, str) and value in ("unknown", "unavailable")
    ) or (type(value) in (int, float) and _finite(value) is None):
        return None
    return value


def condition_matches(condition, state, get_state=None):
    """Unavailable, unknown, missing and nonnumeric values fail closed."""
    checked = normalize_condition(condition)
    if checked is None:
        return False
    current = _state_value(state, checked.get("attribute"))
    if current is None:
        return False
    operator = checked["operator"]
    if operator in STATE_OPERATORS:
        equal = str(current) == checked["value"]
        return equal if operator == "eq" else not equal
    number = None if isinstance(current, bool) else _finite(current)
    if number is None:
        return False
    if operator == "range":
        for key in ("above", "below"):
            if key not in checked:
                continue
            bound = checked[key]
            if "entity_id" in bound:
                threshold = _finite(_state_value(get_state(bound["entity_id"]))) if get_state else None
            else:
                threshold = bound["value"]
            if threshold is None:
                return False
            if key == "above":
                if number < threshold or (number == threshold and not bound["inclusive"]):
                    return False
            elif number > threshold or (number == threshold and not bound["inclusive"]):
                return False
        return True
    value = checked["value"]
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

    def cached_state(entity):
        if entity not in states:
            states[entity] = get_state(entity)
        return states[entity]

    for offset in range(len(steps)):
        index = (start + offset) % len(steps)
        step = steps[index]
        if "condition" not in step:
            return index
        condition = normalize_condition(step["condition"])
        if condition is not None and condition_matches(
            condition, cached_state(condition["entity_id"]), cached_state
        ):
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
