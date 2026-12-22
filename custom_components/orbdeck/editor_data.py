"""Validate browser editor input using the existing options contract."""

from copy import deepcopy
import hashlib
import json
import re

from .const import GRAPH_PERIODS, KINDS
from .countdown_widget import COUNTDOWN_FIELDS
from .text_format import has_text_format, text_format_defaults
from .mdi_icons import has_mdi_icon
from .colors import normalize_color
from .options import normalize_slot, slot_form_values, valid_spanning_scene
from .rotation import normalize_rotation
from .styles import MAX_STYLE_RULES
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
        if data["kind"] in ("disabled", "date", "calendar", "span_text", "text", "analog", "countdown"):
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
        if len(rules) > MAX_STYLE_RULES:
            raise ValueError(f"Orb {key}: too_many_rules")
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
    if not valid_spanning_scene(result):
        raise ValueError("Multi-Orb widgets require the same settings on all five orbs.")
    scenes[scene_id] = {"name": name, "slots": result}
    return scene_options(options, scenes), scene_id


SCENE_FILE_FORMAT = "orbdeck.scene"
SCENE_FILE_VERSION = 1
COUNTDOWN_SCENE_VERSION = 2
TEXT_SCENE_VERSION = 3
MDI_SCENE_VERSION = 4
MAX_SCENE_FILE_BYTES = 65536


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field.")
        result[key] = value
    return result


def _reject_json_constant(value):
    raise ValueError("Non-finite JSON number.")


def _validate_json_unicode(value):
    """Reject escaped unpaired surrogates before HA storage or WebSocket output.

    Both portable formats have a byte limit before parsing. Walk the parsed
    values without recursive calls; valid international text is unchanged.
    """
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            item.encode("utf-8")
        elif isinstance(item, dict):
            pending.extend(item.keys())
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)


def import_scene_draft(scenes, raw):
    """Validate a portable scene and return a new draft without writing storage."""
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > MAX_SCENE_FILE_BYTES:
        raise ValueError("Scene file exceeds 64 KiB.")
    try:
        payload = json.loads(raw, object_pairs_hook=_unique_json_object,
                             parse_constant=_reject_json_constant)
        _validate_json_unicode(payload)
    except (ValueError, RecursionError) as err:
        raise ValueError("Invalid scene JSON.") from err
    if not isinstance(payload, dict) or set(payload) != {"format", "version", "scene"}:
        raise ValueError("Invalid OrbDeck scene file.")
    if (payload["format"] != SCENE_FILE_FORMAT
            or type(payload["version"]) is not int
            or payload["version"] not in (SCENE_FILE_VERSION, COUNTDOWN_SCENE_VERSION, TEXT_SCENE_VERSION, MDI_SCENE_VERSION)):
        raise ValueError("Unsupported OrbDeck scene format or version.")
    scene = payload["scene"]
    if not isinstance(scene, dict) or set(scene) != {"name", "slots"}:
        raise ValueError("Invalid scene structure.")
    name = scene["name"]
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 40:
        raise ValueError("Invalid scene name.")
    name = name.strip()
    slots = scene["slots"]
    if not isinstance(slots, dict) or set(slots) != {"1", "2", "3", "4", "5"}:
        raise ValueError("Exactly five orb slots are required.")
    fields = set(slot_form_values({}))
    beta12_fields = fields - {"date_view", "calendar_view", "calendar_period"}
    legacy_fields = beta12_fields - {"clock_timezone", "clock_seconds"}
    for key, slot in slots.items():
        if has_mdi_icon(slot) and payload["version"] < MDI_SCENE_VERSION:
            raise ValueError(f"Orb {key}: MDI icons require scene file version 4.")
        if isinstance(slot, dict) and slot.get("kind") == "countdown":
            if payload["version"] < COUNTDOWN_SCENE_VERSION or set(slot) != fields | COUNTDOWN_FIELDS:
                raise ValueError(f"Orb {key}: invalid countdown scene file fields.")
            continue
        if isinstance(slot, dict) and has_text_format(slot):
            if payload["version"] < TEXT_SCENE_VERSION or set(slot) != fields | set(text_format_defaults(slot["kind"])):
                raise ValueError(f"Orb {key}: invalid formatted text scene file fields.")
            continue
        if (not isinstance(slot, dict) or (set(slot) not in (fields, beta12_fields) and
                (set(slot) != legacy_fields or slot.get("kind") == "analog"))):
            raise ValueError(f"Orb {key}: invalid scene file fields.")
    if len(scenes) >= MAX_SCENES:
        raise ValueError("Scene library is full.")
    base = name
    index = 2
    while scene_name_error(name, scenes, None):
        suffix = f" ({index})"
        name = base[:40-len(suffix)] + suffix
        index += 1
    # Use the normal editor validation; discard the temporary ID and catalog.
    options, key = save_layout({"scenes": scenes}, None, name, slots)
    normalized = options["scenes"][key]["slots"]
    return {"id": None, "name": name, "slots": {
        str(i): slot_form_values(normalized.get(str(i), {}))
        for i in range(1, 6)
    }}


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
