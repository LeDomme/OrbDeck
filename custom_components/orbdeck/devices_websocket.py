"""Admin-only dashboard for independently addressed companion devices."""

import probatio as vol

from homeassistant.components import websocket_api
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .catalog import get_catalog
from .const import CONF_PREFIX, CONF_ROTATION_ENABLED, CONF_ROTATION_EPOCH, DOMAIN
from .device import matching_mac

ACTIONS = ("activate_scene", "return_to_clock", "assign_rotation", "start_rotation", "stop_rotation")


def _native_device(hass, registry, entry):
    """Match the exact ESPHome prefix or previously verified MAC, never a title."""
    prefix = entry.data[CONF_PREFIX]
    cached_mac = entry.data.get("device_mac")
    exact, cached = [], []
    for native in hass.config_entries.async_entries("esphome"):
        runtime = getattr(native, "runtime_data", None)
        mac = matching_mac(prefix, runtime)
        if mac is not None:
            exact.append((runtime, registry.async_get_device_by_connection(
                (dr.CONNECTION_NETWORK_MAC, mac), native.entry_id)))
        elif cached_mac:
            info = getattr(runtime, "device_info", None)
            # Do not reuse a stale link once the verified device is renamed.
            if info is not None and (info.name.replace("-", "_") != prefix
                                     or dr.format_mac(info.mac_address) != cached_mac):
                continue
            device = registry.async_get_device_by_connection(
                (dr.CONNECTION_NETWORK_MAC, cached_mac), native.entry_id)
            if device is not None:
                cached.append((runtime, device))
    matches = exact or cached
    if len(matches) == 1:
        return (*matches[0], False)
    return None, None, len(matches) > 1


def _diagnostic(hass, native, name):
    """Use only the linked native firmware diagnostic; no inferred presentation."""
    if native is None:
        return None
    entries = [entity for entity in er.async_entries_for_device(er.async_get(hass), native.id)
               if entity.platform == "esphome" and entity.original_name == name]
    if len(entries) != 1:
        return None
    state = hass.states.get(entries[0].entity_id)
    if state is None or state.state in ("unknown", "unavailable"):
        return None
    return state.state


def device_snapshot(hass):
    catalog = get_catalog(hass)
    registry = dr.async_get(hass)
    loaded = {e.entry_id: e.runtime_data for e in hass.config_entries.async_loaded_entries(DOMAIN)
              if getattr(e, "runtime_data", None) is not None}
    devices = []
    entries = hass.config_entries.async_entries(DOMAIN)
    for entry in entries:
        dispatcher = loaded.get(entry.entry_id)
        companion = registry.async_get_device_by_identifier(
            (DOMAIN, entry.data[CONF_PREFIX]), entry.entry_id)
        runtime, native, ambiguous = _native_device(hass, registry, entry)
        ambiguous = ambiguous or sum(e.data[CONF_PREFIX] == entry.data[CONF_PREFIX] for e in entries) > 1
        if ambiguous:
            native = None
        actions = dispatcher is not None and dispatcher.available()
        available = getattr(runtime, "available", None)
        state = ("ambiguous" if ambiguous else "not_loaded" if dispatcher is None else
                 "offline" if available is False or not actions else
                 "online" if available is True else "unknown")
        rotation_id = catalog.assigned_rotation(entry.entry_id)
        rotation = catalog.rotation(entry)
        enabled = (dispatcher.rotation_enabled if dispatcher is not None else
                   entry.options.get(CONF_ROTATION_ENABLED) is True and
                   entry.options.get(CONF_ROTATION_EPOCH, 0) == catalog.rotation_epoch(entry))
        active = dispatcher.rotation_active if dispatcher is not None else False
        devices.append({
            "id": entry.entry_id,
            "title": (companion.name_by_user or companion.name or entry.title)
                     if companion is not None else entry.title,
            "companion_device_id": companion.id if companion else None,
            "native_device_id": native.id if native else None,
            "status": state,
            "can_display": bool(actions and state not in ("offline", "ambiguous")),
            "can_assign": not ambiguous,
            "loaded": dispatcher is not None,
            "scene_id": dispatcher.scene_id if dispatcher is not None else None,
            "presentation": _diagnostic(hass, native, "Effective Scene") if state in ("online", "unknown") else None,
            "presentation_layer": _diagnostic(hass, native, "Scene Layer") if state in ("online", "unknown") else None,
            "rotation_id": rotation_id,
            "rotation_enabled": enabled,
            "rotation_active": active,
            "rotation_pending": dispatcher.rotation_pending if dispatcher is not None else enabled,
            "rotation_waiting": dispatcher.rotation_waiting if dispatcher is not None else False,
            "rotation_step": dispatcher.rotation_step if dispatcher is not None else None,
            "step_number": (dispatcher.rotation_index + 1 if dispatcher is not None
                            and dispatcher.rotation_index is not None else None),
            "total_steps": len(rotation),
        })
    return {
        "revision": catalog.rotation_revision,
        "scenes": [{"id": key, "name": scene["name"]} for key, scene in catalog.scenes.items()],
        "rotations": [{"id": key, "name": r["name"], "steps": len(r["steps"])}
                      for key, r in catalog.rotations.items()],
        "devices": devices,
    }


async def device_action(hass, msg):
    """Only call existing dispatcher/catalog paths for one selected entry."""
    catalog = get_catalog(hass)
    entries = hass.config_entries.async_entries(DOMAIN)
    entry = next((e for e in entries if e.entry_id == msg["entry_id"]), None)
    if entry is None:
        raise ValueError("OrbDeck device no longer exists.")
    action = msg["action"]
    runtime, _, ambiguous = _native_device(hass, dr.async_get(hass), entry)
    if ambiguous or sum(e.data[CONF_PREFIX] == entry.data[CONF_PREFIX] for e in entries) > 1:
        raise ValueError("Multiple ESPHome or companion devices match this OrbDeck. Resolve the conflicting device links first.")
    if action == "assign_rotation":
        if "rotation_id" not in msg or "revision" not in msg:
            raise ValueError("Choose a rotation and review the current configuration.")
        await catalog.assign_rotation(entry.entry_id, msg["rotation_id"], msg["revision"])
        return
    dispatcher = next((getattr(e, "runtime_data", None)
                       for e in hass.config_entries.async_loaded_entries(DOMAIN)
                       if e.entry_id == entry.entry_id), None)
    if dispatcher is None:
        raise ValueError("OrbDeck companion is not loaded.")
    if action == "stop_rotation":
        # Stopping also clears a pending persistent intent. No connectivity
        # prerequisite: the native dispatcher already handles offline stop.
        await dispatcher.stop_rotation()
        return
    if getattr(runtime, "available", None) is False or not dispatcher.available():
        raise ValueError("OrbDeck is unavailable. Reconnect it to control the display.")
    if action == "activate_scene":
        scene_id = msg.get("scene_id")
        if not isinstance(scene_id, str):
            raise ValueError("Choose a saved scene.")
        await dispatcher.activate_scene_id(scene_id)
    elif action == "return_to_clock":
        await dispatcher.return_to_clock()
    elif action == "start_rotation":
        await dispatcher.start_rotation()
    else:
        raise ValueError("Unknown device action.")


@websocket_api.websocket_command({"type": "orbdeck/editor/devices/load"})
@websocket_api.require_admin
@callback
def _load(hass, connection, msg):
    connection.send_result(msg["id"], device_snapshot(hass))


@websocket_api.websocket_command({
    "type": "orbdeck/editor/devices/action",
    vol.Required("entry_id"): vol.All(str, vol.Length(min=1, max=128)),
    vol.Required("action"): vol.In(ACTIONS),
    vol.Optional("scene_id"): vol.All(str, vol.Length(min=1, max=128)),
    vol.Optional("rotation_id"): vol.Any(None, vol.All(str, vol.Length(min=1, max=128))),
    vol.Optional("revision"): vol.All(str, vol.Length(min=1, max=128)),
})
@websocket_api.require_admin
@websocket_api.async_response
async def _action(hass, connection, msg):
    try:
        await device_action(hass, msg)
    except (ValueError, HomeAssistantError) as err:
        connection.send_error(msg["id"], "device_error", str(err))
    else:
        connection.send_result(msg["id"], device_snapshot(hass))


def register_device_commands(hass):
    for command in (_load, _action):
        websocket_api.async_register_command(hass, command)
