"""Persist named widget layouts without changing the firmware protocol."""

from copy import deepcopy
from uuid import uuid4

MAX_SCENES = 100
DEFAULT_SCENE_ID = "default"


def load_scenes(options):
    """Adapt legacy single-layout options without mutating the config entry."""
    if options.get("scenes"):
        return deepcopy(options["scenes"])
    return {DEFAULT_SCENE_ID: {
        "name": "Default",
        "slots": deepcopy(options.get("slots", {})),
    }}


def new_scene_id():
    return uuid4().hex


def scene_name_error(name, scenes, scene_id):
    """Names are unique, case-insensitive, and suitable for select options."""
    if not name or len(name) > 40:
        return "invalid_scene_name"
    if any(other["name"].casefold() == name.casefold()
           for key, other in scenes.items() if key != scene_id):
        return "duplicate_scene_name"
    return None


def scene_options(options, scenes):
    """Write the new schema, retaining unrelated options."""
    result = dict(options)
    result.pop("slots", None)
    result["scenes"] = deepcopy(scenes)
    return result


def merge_legacy_entries(data, entries):
    """Import each entry once without mutating its options or truncating scenes."""
    result = deepcopy(data)
    scenes = result.setdefault("scenes", {})
    imports = result.setdefault("imports", {})
    for entry_id, options in entries:
        if entry_id in imports:
            continue
        mapping = {}
        legacy = load_scenes(options) if options.get("scenes") or options.get("slots") else {}
        for old_id, scene in legacy.items():
            same = next((key for key, existing in scenes.items() if existing == scene), None)
            if same is not None:
                mapping[old_id] = same
                continue
            key = old_id if old_id not in scenes else new_scene_id()
            name = scene["name"]
            if scene_name_error(name, scenes, key):
                base = name or "Scene"
                index = 2
                while True:
                    suffix = f" ({index})"
                    name = base[:40-len(suffix)] + suffix
                    if not scene_name_error(name, scenes, key):
                        break
                    index += 1
            scenes[key] = {**deepcopy(scene), "name": name}
            mapping[old_id] = key
        imports[entry_id] = mapping
    if not scenes:
        scenes[DEFAULT_SCENE_ID] = {"name": "Default", "slots": {}}
    return result


def map_legacy_scene(data, entry_id, scene_id):
    return data.get("imports", {}).get(entry_id, {}).get(scene_id, scene_id)


def catalog_rotation_options(data, entry_id, options):
    """Interpret legacy playlists without modifying archived options."""
    result = dict(options)
    steps = options.get("rotation", [])
    if not options.get("catalog_rotation") and isinstance(steps, list):
        result["rotation"] = [
            {**step, "scene_id": map_legacy_scene(data, entry_id, step["scene_id"])}
            for step in steps if isinstance(step, dict) and isinstance(step.get("scene_id"), str)
        ]
    return result
