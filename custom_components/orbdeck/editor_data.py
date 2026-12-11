"""Validate browser editor input using the existing options contract."""

from copy import deepcopy
import hashlib
import json
import re

from .const import GRAPH_PERIODS, KINDS
from .colors import normalize_color
from .options import normalize_slot
from .rotation import normalize_rotation
from .scenes import MAX_SCENES, load_scenes, new_scene_id, scene_name_error, scene_options


def options_revision(options):
    return hashlib.sha256(json.dumps(dict(options), sort_keys=True).encode()).hexdigest()


def save_layout(options, scene_id, name, slots):
    """Build new options without mutating existing scenes or rotation."""
    scenes = load_scenes(options)
    if scene_id is None:
        if len(scenes) >= MAX_SCENES:
            raise ValueError("scene_limit")
        scene_id = new_scene_id()
    elif scene_id not in scenes:
        raise ValueError("unknown_scene")
    name = name.strip()
    if error := scene_name_error(name, scenes, scene_id):
        raise ValueError(error)
    if not isinstance(slots, dict) or set(slots) != {"1", "2", "3", "4", "5"}:
        raise ValueError("exactly_five_slots_required")
    result = {}
    for key, data in slots.items():
        if not isinstance(data, dict) or data.get("kind") not in KINDS:
            raise ValueError(f"Orb {key}: invalid kind")
        if data["kind"] in ("disabled", "date", "calendar"):
            config, error = normalize_slot(data)
            if error:
                raise ValueError(f"Orb {key}: {error}")
            if config is not None:
                result[key] = config
            continue
        for field, limit in (("entity_id", 255), ("label", 10), ("unit", 7)):
            value = data.get(field, "")
            if not isinstance(value, str) or len(value) > limit:
                raise ValueError(f"Orb {key}: invalid {field}")
        if not re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]+", data.get("entity_id", "")):
            raise ValueError(f"Orb {key}: invalid entity ID")
        if normalize_color(data.get("color")) is None or data.get("graph_minutes") not in GRAPH_PERIODS:
            raise ValueError(f"Orb {key}: invalid color or history period")
        if not isinstance(data.get("graph_auto_scale"), bool):
            raise ValueError(f"Orb {key}: invalid automatic scale")
        rules = data.get("status_rules" if data["kind"] == "status" else "threshold_rules", [])
        if not isinstance(rules, list):
            raise ValueError(f"Orb {key}: invalid rules")
        for rule in rules:
            if not isinstance(rule, dict) or (data["kind"] == "status" and any(
                not isinstance(rule.get(field, ""), str) for field in ("state", "text")
            )):
                raise ValueError(f"Orb {key}: invalid rule")
        config, error = normalize_slot(data)
        if error:
            raise ValueError(f"Orb {key}: {error}")
        if config is not None:
            result[key] = config
    scenes[scene_id] = {"name": name, "slots": result}
    return scene_options(options, scenes), scene_id


def delete_layout(scenes, scene_id):
    """Remove a shared scene without mutating the catalog snapshot."""
    if scene_id not in scenes:
        raise ValueError("unknown_scene")
    if len(scenes) <= 1:
        raise ValueError("last_scene")
    result = deepcopy(scenes)
    del result[scene_id]
    return result


def rotation_revision(options):
    """Fingerprint only persistent playlist inputs, not unrelated options."""
    return options_revision({
        "rotation": options.get("rotation", []),
        "catalog_rotation": options.get("catalog_rotation", False),
    })


def save_rotation_options(options, scenes, steps, revision):
    """Validate a playlist and preserve all unrelated device options."""
    if revision != rotation_revision(options):
        raise ValueError("rotation_conflict")
    normalized, error = normalize_rotation(steps, scenes)
    if error:
        raise ValueError(error)
    return {**options, "rotation": normalized, "catalog_rotation": True}
