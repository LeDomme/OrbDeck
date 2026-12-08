"""Persist named widget layouts without changing the firmware protocol."""

from copy import deepcopy
from uuid import uuid4

MAX_SCENES = 20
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
