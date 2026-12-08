"""Validate persistent rotation playlists (runtime state is never persisted)."""

import math

CLOCK_STEP = "__clock__"
MAX_STEPS = 40
MIN_DURATION = 5
MAX_DURATION = 3600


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
        try:
            duration = float(step.get("duration"))
        except (ValueError, TypeError, OverflowError):
            return [], "invalid_rotation_duration"
        if not math.isfinite(duration) or not duration.is_integer() or not MIN_DURATION <= duration <= MAX_DURATION:
            return [], "invalid_rotation_duration"
        result.append({"scene_id": scene_id, "duration": int(duration)})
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
