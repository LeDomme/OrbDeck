"""Shared named rotation definitions and lossless one-time legacy migration."""
from copy import deepcopy
from uuid import uuid4

from .rotation import load_rotation, normalize_rotation
from .scenes import catalog_rotation_options

MAX_ROTATIONS = 100
NO_ROTATION = "No rotation"


def unique_name(base, rotations):
    names = {r["name"].casefold() for r in rotations.values()} | {NO_ROTATION.casefold()}
    base = base.strip()[:40] or "Rotation"
    name, n = base, 2
    while name.casefold() in names:
        suffix = f" ({n})"
        name = base[:40-len(suffix)] + suffix
        n += 1
    return name


def migrate_rotations(data, entries):
    """Keep archived entry options unchanged; mark even empty entries migrated."""
    result = deepcopy(data)
    rotations = result.setdefault("rotations", {})
    assignments = result.setdefault("rotation_assignments", {})
    for entry_id, title, options in entries:
        if entry_id in assignments:
            continue
        steps = load_rotation(catalog_rotation_options(result, entry_id, options), result["scenes"])
        rotation_id = None
        if steps:
            rotation_id = next((key for key, r in rotations.items() if r["steps"] == steps), None)
            if rotation_id is None:
                rotation_id = uuid4().hex
                rotations[rotation_id] = {"name": unique_name(title + " rotation", rotations), "steps": steps}
        assignments[entry_id] = rotation_id
    return result


def effective_rotation(data, entry_id):
    rotation_id = data.get("rotation_assignments", {}).get(entry_id)
    rotation = data.get("rotations", {}).get(rotation_id, {})
    return load_rotation({"rotation": rotation.get("steps", [])}, data["scenes"])


def validate_definition(rotations, rotation_id, name, steps, scenes):
    if rotation_id is None:
        if len(rotations) >= MAX_ROTATIONS:
            raise ValueError("At most 100 new rotations are supported.")
        rotation_id = uuid4().hex
    elif rotation_id not in rotations:
        raise ValueError("Rotation no longer exists.")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 40:
        raise ValueError("Enter a rotation name (1–40 characters).")
    name = name.strip()
    if name.casefold() == NO_ROTATION.casefold() or any(
        key != rotation_id and r["name"].casefold() == name.casefold() for key, r in rotations.items()
    ):
        raise ValueError("Choose a unique rotation name.")
    normalized, error = normalize_rotation(steps, scenes)
    if error:
        raise ValueError({"rotation_limit": "Too many rotation steps.",
                          "invalid_rotation_scene": "Choose a saved scene or the base clock.",
                          "invalid_rotation_duration": "Duration must be a whole number within the allowed range.",
                          "invalid_rotation_condition": "Choose a valid condition entity, comparison and value for each conditional step."}.get(error, error))
    return rotation_id, {"name": name, "steps": normalized}


def prune_deleted_scenes(data):
    for rotation in data.get("rotations", {}).values():
        rotation["steps"] = load_rotation({"rotation": rotation["steps"]}, data["scenes"])
    return data
