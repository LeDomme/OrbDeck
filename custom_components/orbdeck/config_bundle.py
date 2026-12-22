"""Portable, secret-free configuration bundles and deterministic merge planning."""

from copy import deepcopy
import hashlib
import json
import math
import re
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, UUID, uuid5

from .editor_data import _reject_json_constant, _unique_json_object, _validate_json_unicode, save_layout
from .options import slot_form_values
from .text_format import has_text_format, text_format_defaults
from .mdi_icons import has_mdi_icon
from .rotation import CLOCK_STEP, condition_entity_ids, normalize_rotation
from .rotation_library import MAX_ROTATIONS, NO_ROTATION, unique_name
from .scenes import MAX_SCENES
from .source_data import MAX_SOURCES, normalize_source

FORMAT = "orbdeck.configuration"
VERSION = 6
TEXT_VERSION = 5
COUNTDOWN_VERSION = 4
RANGE_VERSION = 3
CONDITION_VERSION = 2
LEGACY_VERSION = 1
MAX_BYTES = 2 * 1024 * 1024
MAX_DEVICES = 100
_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
_ENTITY = re.compile(r"[a-z0-9_]+\.[a-z0-9_]+")
_SLOT_KEYS = {"1", "2", "3", "4", "5"}
_FORM = slot_form_values({})
_SOURCE_KEYS = {"id", "name", "url", "format", "interval", "fields", "requires_headers"}
_FIELD_KEYS = {"id", "name", "type", "path", "unit", "entity_id"}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _object(value, keys, message):
    _require(isinstance(value, dict) and set(value) == keys, message)
    return value


def _identifier(value):
    return isinstance(value, str) and _ID.fullmatch(value) and value != CLOCK_STEP


def _uuid(value):
    if not isinstance(value, str) or len(value) != 32:
        return False
    try:
        return UUID(value).hex == value
    except ValueError:
        return False


def _entity(value):
    return isinstance(value, str) and len(value) <= 255 and _ENTITY.fullmatch(value)


def _name(value, limit):
    return isinstance(value, str) and 1 <= len(value.strip()) <= limit and value == value.strip()


def _number(value):
    return type(value) in (float, int) and math.isfinite(value)


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                     allow_nan=False).encode()).hexdigest()


def _slot_form(slot):
    form = slot_form_values({"kind": "countdown"}) if isinstance(slot, dict) and slot.get("kind") == "countdown" else _FORM
    if isinstance(slot, dict) and has_text_format(slot):
        form = {**form, **text_format_defaults(slot["kind"])}
    _object(slot, set(form), "Invalid widget fields.")
    if slot["kind"] == "countdown" and slot["countdown_source"] == "target":
        _require(slot["entity_id"] == "", "Fixed countdowns cannot reference entities.")
    # Validate inactive fields too; never silently accept extra nested data or
    # non-finite numbers in a portable document.
    for key, default in form.items():
        value = slot[key]
        if isinstance(default, str):
            _require(isinstance(value, str) and len(value) <= 255, "Invalid widget text.")
        elif type(default) is bool:
            _require(type(value) is bool, "Invalid widget checkbox.")
        elif type(default) in (float, int):
            _require(_number(value), "Invalid widget number.")
        elif isinstance(default, list):
            _require(isinstance(value, list) and len(value) <= 10, "Invalid widget rules.")
            for rule in value:
                if key == "status_rules":
                    _object(rule, {"state", "text", "color"}, "Invalid status rule.")
                    _require(all(isinstance(rule[x], str) for x in rule), "Invalid status rule.")
                    _require(len(rule["state"]) <= 64 and len(rule["text"]) <= 8
                             and len(rule["color"]) <= 32, "Invalid status rule.")
                else:
                    _object(rule, {"threshold", "color"}, "Invalid threshold rule.")
                    _require(_number(rule["threshold"]) and isinstance(rule["color"], str)
                             and len(rule["color"]) <= 32, "Invalid threshold rule.")
    return slot


def _scene(scene_id, scene):
    _object(scene, {"name", "slots"}, "Invalid scene.")
    _require(_name(scene["name"], 40), "Invalid scene name.")
    slots = _object(scene["slots"], _SLOT_KEYS, "Exactly five orb slots are required.")
    for slot in slots.values():
        _slot_form(slot)
    # Reuse the same normalization, ranges, entity and all-orb invariants
    # as a normal saved scene.
    result, _ = save_layout({"scenes": {scene_id: {"name": scene["name"], "slots": {}}}},
                            scene_id, scene["name"], slots)
    return result["scenes"][scene_id]


def _portable_source(source, entity_ids):
    return {
        "id": source["id"], "name": source["name"], "url": source["url"],
        "format": source["format"], "interval": source["interval"],
        "requires_headers": bool(source["headers"] or source.get("needs_headers")),
        "fields": [{**field, "entity_id": entity_ids.get(field["id"])}
                   for field in source["fields"]],
    }


def _source(source):
    _object(source, _SOURCE_KEYS, "Invalid API source fields; headers are not supported in bundles.")
    _require(_uuid(source["id"]) and type(source["requires_headers"]) is bool,
             "Invalid API source identity.")
    _require(isinstance(source["fields"], list) and 1 <= len(source["fields"]) <= 16,
             "Invalid API field count.")
    fields = []
    for field in source["fields"]:
        _object(field, _FIELD_KEYS, "Invalid API field.")
        _require(_uuid(field["id"]) and (field["entity_id"] is None or
                 (_entity(field["entity_id"]) and field["entity_id"].startswith("sensor."))),
                 "Invalid API field identity.")
        fields.append({k: v for k, v in field.items() if k != "entity_id"})
    # Supply the known portable IDs as previous IDs to the normal validation;
    # all headers are deliberately empty, never read from the document.
    data = {k: v for k, v in source.items() if k != "requires_headers"}
    data.update(fields=fields, headers={}, headers_mode="clear")
    normalized = normalize_source(data, {"id": source["id"], "fields": fields, "headers": {}})
    _require(normalized["fields"] == fields and normalized["name"] == source["name"],
             "Non-canonical API source.")
    if source["requires_headers"]:
        _require(urlsplit(source["url"]).scheme == "https", "Protected API sources require HTTPS.")
        normalized["needs_headers"] = True
    return normalized


def export_bundle(data, devices, entity_ids):
    """Export saved configuration only; never include private store internals."""
    rotations = data.get("rotations", {})
    # Retain version-1 portability when no conditional steps are present.
    conditions = [step["condition"] for r in rotations.values() for step in r["steps"] if "condition" in step]
    version = (RANGE_VERSION if any(isinstance(c, dict) and (c.get("operator") == "range" or "attribute" in c) for c in conditions)
               else CONDITION_VERSION if conditions else LEGACY_VERSION)
    if any(slot.get("kind") == "countdown" for scene in data["scenes"].values() for slot in scene["slots"].values()):
        version = COUNTDOWN_VERSION
    if any(has_text_format(slot) for scene in data["scenes"].values() for slot in scene["slots"].values()):
        version = TEXT_VERSION
    if any(has_mdi_icon(slot) for scene in data["scenes"].values() for slot in scene["slots"].values()):
        version = VERSION
    result = {
        "format": FORMAT, "version": version,
        "scenes": {key: {"name": scene["name"], "slots": {
            str(i): slot_form_values(scene["slots"].get(str(i), {})) for i in range(1, 6)
        }} for key, scene in data["scenes"].items()},
        "rotations": deepcopy(rotations),
        "sources": [_portable_source(s, entity_ids) for s in data.get("api_sources", {}).values()],
        "devices": [{"id": key, "title": title,
                     "rotation_id": data.get("rotation_assignments", {}).get(key)}
                    for key, title in devices.items()],
    }
    # Enforce the import bounds before offering an unusable download.
    try:
        parse_bundle(json.dumps(result, ensure_ascii=True, allow_nan=False))
    except (ValueError, TypeError, OverflowError, RecursionError):
        raise ValueError("This configuration cannot be represented in a valid portable bundle.") from None
    return result


def parse_bundle(raw):
    _require(isinstance(raw, str) and len(raw) <= MAX_BYTES and len(raw.encode("utf-8")) <= MAX_BYTES,
             "Configuration file exceeds 2 MiB.")
    try:
        bundle = json.loads(raw, object_pairs_hook=_unique_json_object,
                            parse_constant=_reject_json_constant)
        _validate_json_unicode(bundle)
        _object(bundle, {"format", "version", "scenes", "rotations", "sources", "devices"},
                "Invalid OrbDeck configuration file.")
        _require(bundle["format"] == FORMAT and type(bundle["version"]) is int
                 and bundle["version"] in (LEGACY_VERSION, CONDITION_VERSION, RANGE_VERSION, COUNTDOWN_VERSION, TEXT_VERSION, VERSION), "Unsupported configuration format or version.")
        scenes = bundle["scenes"]
        _require(isinstance(scenes, dict) and 1 <= len(scenes) <= MAX_SCENES, "Invalid scene count.")
        names = set()
        for key, scene in scenes.items():
            _require(_identifier(key), "Invalid scene identity.")
            normalized = _scene(key, scene)
            _require(bundle["version"] >= COUNTDOWN_VERSION or all(slot.get("kind") != "countdown" for slot in normalized["slots"].values()), "Countdown widgets require configuration version 4.")
            _require(bundle["version"] >= TEXT_VERSION or not any(has_text_format(slot) for slot in scene["slots"].values()), "Formatted text requires configuration version 5.")
            _require(bundle["version"] >= VERSION or not any(has_mdi_icon(slot) for slot in scene["slots"].values()), "MDI icons require configuration version 6.")
            _require(normalized["name"].casefold() not in names, "Duplicate scene name.")
            names.add(normalized["name"].casefold())
        rotations = bundle["rotations"]
        _require(isinstance(rotations, dict) and len(rotations) <= MAX_ROTATIONS, "Invalid rotation count.")
        names = {NO_ROTATION.casefold()}
        for key, rotation in rotations.items():
            _require(_identifier(key), "Invalid rotation identity.")
            _object(rotation, {"name", "steps"}, "Invalid rotation.")
            name = rotation["name"]
            _require(_name(name, 40) and name.casefold() not in names, "Invalid or duplicate rotation name.")
            names.add(name.casefold())
            _, error = normalize_rotation(rotation["steps"], scenes)
            _require(not error and all(type(step["duration"]) is int
                     and ("condition" not in step or (
                         bundle["version"] >= CONDITION_VERSION and (
                             bundle["version"] >= RANGE_VERSION or (
                                 step["condition"]["operator"] != "range" and "attribute" not in step["condition"]
                             )
                         )
                     ))
                     for step in rotation["steps"]), "Invalid rotation steps.")
        sources = bundle["sources"]
        _require(isinstance(sources, list) and len(sources) <= MAX_SOURCES, "Invalid API source count.")
        names, ids, fields, entities = set(), set(), set(), set()
        for source in sources:
            _source(source)
            _require(source["id"] not in ids and source["name"].casefold() not in names,
                     "Duplicate API source.")
            ids.add(source["id"])
            names.add(source["name"].casefold())
            for field in source["fields"]:
                _require(field["id"] not in fields, "Duplicate API field.")
                fields.add(field["id"])
                if field["entity_id"] is not None:
                    _require(field["entity_id"] not in entities, "Duplicate API field entity.")
                    entities.add(field["entity_id"])
        devices = bundle["devices"]
        _require(isinstance(devices, list) and len(devices) <= MAX_DEVICES, "Invalid device count.")
        ids = set()
        for device in devices:
            _object(device, {"id", "title", "rotation_id"}, "Invalid device assignment.")
            _require(_identifier(device["id"]) and device["id"] not in ids
                     and isinstance(device["title"], str) and len(device["title"]) <= 255
                     and (device["rotation_id"] is None or (
                         isinstance(device["rotation_id"], str) and device["rotation_id"] in rotations)),
                     "Invalid device assignment.")
            ids.add(device["id"])
    except (TypeError, KeyError, OverflowError, RecursionError, AttributeError, UnicodeError) as err:
        raise ValueError("Invalid configuration structure.") from err
    return bundle


def _allocate(original, kind, occupied, seed, permitted=lambda _: True):
    index, candidate = 0, original
    while candidate in occupied or not permitted(candidate):
        index += 1
        candidate = uuid5(NAMESPACE_URL, f"orbdeck:{seed}:{kind}:{original}:{index}").hex
        if index > 1000:
            raise ValueError("Could not allocate a unique import identity.")
    return candidate


def _copy_name(name, values, limit, reserved=()):
    names = {v["name"].casefold() for v in values.values()} | set(reserved)
    base, index = name, 2
    while name.casefold() in names:
        suffix = f" ({index})"
        name = base[:limit-len(suffix)] + suffix
        index += 1
    return name


def plan_import(bundle, current, devices, entity_ids, occupied_entities, lookup_field,
                entity_map, device_map, revision):
    """Build a deterministic, side-effect-free merged snapshot and its preview.

    Existing IDs with equal content are reused. Other collisions make copies;
    only explicit device mappings can change existing assignments.
    """
    _require(isinstance(entity_map, dict) and isinstance(device_map, dict),
             "Invalid mappings.")
    seed = _digest(bundle)
    data = deepcopy(current)
    scenes, rotations = data["scenes"], data.setdefault("rotations", {})
    sources = data.setdefault("api_sources", {})
    hints = data.setdefault("api_entity_ids", {})
    assignments = data.setdefault("rotation_assignments", {})
    ref_map, source_rows, scene_rows, rotation_rows = {}, [], [], []
    field_ids = {f["id"] for source in sources.values() for f in source["fields"]}
    occupied = set(occupied_entities)
    for portable in bundle["sources"]:
        incoming = _source(portable)
        old_id = incoming["id"]
        previous = sources.get(old_id)
        # Reuse only an exact definition with the same stable IDs. Retain the
        # destination credentials, never replace or forward them to a new URL.
        comparable = {k: v for k, v in portable.items() if k != "fields"}
        comparable["fields"] = incoming["fields"]
        same = False
        if previous:
            public = _portable_source(previous, {})
            public["fields"] = previous["fields"]
            same = public == comparable
        if same:
            target = previous
            for field in portable["fields"]:
                entity = field["entity_id"]
                target_id = entity_ids.get(field["id"])
                if entity:
                    _require(bool(target_id), "API sensors are not ready. Reload and retry.")
                    ref_map[entity] = target_id
        else:
            _require(len(sources) < MAX_SOURCES, "API source library is full.")
            target = deepcopy(incoming)
            target["id"] = _allocate(old_id, "source", sources, seed)
            target["name"] = _copy_name(target["name"], sources, 60)
            for original, field in zip(portable["fields"], target["fields"]):
                # Newly imported sensors have an explicit, deterministic
                # reserved entity ID. Check both the HA registry and state
                # machine, not just other OrbDeck sources.
                new_id = _allocate(field["id"], "field", field_ids, seed,
                    lambda key: lookup_field(key) is None and
                    "sensor.orbdeck_api_" + key not in occupied)
                field_ids.add(new_id)
                field["id"] = new_id
                new_entity = "sensor.orbdeck_api_" + new_id
                hints[new_id] = new_entity
                occupied.add(new_entity)
                if original["entity_id"]:
                    ref_map[original["entity_id"]] = new_entity
            sources[target["id"]] = target
        source_rows.append({"name": target["name"], "action": "reuse" if same else "add",
                            "url": target["url"], "fields": [f["name"] for f in target["fields"]],
                            "requires_headers": bool(target.get("needs_headers"))})

    references = sorted({slot["entity_id"] for scene in bundle["scenes"].values()
                         for slot in scene["slots"].values() if slot["entity_id"]} |
                        {entity for r in bundle["rotations"].values() for step in r["steps"]
                         if "condition" in step for entity in condition_entity_ids(step["condition"])})
    external = set(references) - set(ref_map)
    _require(set(entity_map) <= external, "Unknown or automatic API entity mapping.")
    entity_rows = []
    for entity in references:
        automatic = entity in ref_map
        target = ref_map[entity] if automatic else entity_map.get(entity, entity)
        _require(_entity(target), "Enter a valid Home Assistant entity ID.")
        entity_rows.append({"from": entity, "to": target, "automatic": automatic,
                            "available": target in occupied})
        ref_map[entity] = target

    scene_ids = {}
    for key, portable in bundle["scenes"].items():
        mapped = deepcopy(portable)
        for slot in mapped["slots"].values():
            if slot["entity_id"]:
                slot["entity_id"] = ref_map[slot["entity_id"]]
        normalized = _scene(key, mapped)
        # Compare normalized form values, including legacy sparse defaults.
        previous = scenes.get(key)
        same = previous is not None and previous["name"] == normalized["name"] and all(
            slot_form_values(previous["slots"].get(str(i), {})) ==
            slot_form_values(normalized["slots"].get(str(i), {})) for i in range(1, 6))
        if same:
            target = key
        else:
            _require(len(scenes) < MAX_SCENES, "Scene library is full.")
            target = _allocate(key, "scene", scenes, seed)
            normalized["name"] = _copy_name(normalized["name"], scenes, 40)
            scenes[target] = normalized
        scene_ids[key] = target
        scene_rows.append({"name": scenes[target]["name"], "action": "reuse" if same else "add"})

    rotation_ids = {}
    for key, rotation in bundle["rotations"].items():
        steps = deepcopy(rotation["steps"])
        for step in steps:
            step["scene_id"] = scene_ids.get(step["scene_id"], step["scene_id"])
            if "condition" in step:
                condition = step["condition"]
                condition["entity_id"] = ref_map[condition["entity_id"]]
                for bound in ("above", "below"):
                    if "entity_id" in condition.get(bound, {}):
                        condition[bound]["entity_id"] = ref_map[condition[bound]["entity_id"]]
        normalized, error = normalize_rotation(steps, scenes)
        _require(not error, "Invalid mapped rotation steps.")
        mapped = {"name": rotation["name"], "steps": normalized}
        same = rotations.get(key) == mapped
        if same:
            target = key
        else:
            _require(len(rotations) < MAX_ROTATIONS, "Rotation library is full.")
            target = _allocate(key, "rotation", rotations, seed)
            mapped["name"] = unique_name(mapped["name"], rotations)
            rotations[target] = mapped
        rotation_ids[key] = target
        rotation_rows.append({"name": rotations[target]["name"], "action": "reuse" if same else "add"})

    _require(set(device_map) <= {d["id"] for d in bundle["devices"]}, "Unknown device mapping.")
    device_rows, used = [], set()
    for device in bundle["devices"]:
        old_id = device["id"]
        target = device_map.get(old_id, old_id if old_id in devices else None)
        _require(target is None or (isinstance(target, str) and target in devices and target not in used),
                 "Choose distinct installed OrbDeck devices or Skip.")
        rotation_id = rotation_ids.get(device["rotation_id"])
        if target is not None:
            used.add(target)
            assignments[target] = rotation_id
        device_rows.append({"id": old_id, "title": device["title"], "target": target,
                            "rotation": rotations[rotation_id]["name"] if rotation_id else NO_ROTATION,
                            "changes": target is not None and
                            current.get("rotation_assignments", {}).get(target) != rotation_id})

    preview = {"scenes": scene_rows, "rotations": rotation_rows, "sources": source_rows,
               "entities": entity_rows, "devices": device_rows,
               "targets": [{"id": key, "title": value} for key, value in devices.items()]}
    # No secret-bearing catalog contents enter the browser-visible token. The
    # revision is constructed from independent optimistic revisions.
    preview["token"] = _digest([revision, seed, entity_map, device_map, preview])
    return data, preview
