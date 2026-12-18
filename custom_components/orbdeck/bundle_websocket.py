"""Admin-only portable configuration download, preview and explicit merge."""

import probatio as vol
from homeassistant.components import websocket_api
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .catalog import get_catalog
from .config_bundle import export_bundle, parse_bundle, plan_import, MAX_BYTES, MAX_DEVICES
from .const import DOMAIN
from .source_registry import SOURCES_KEY


def _context(hass):
    catalog = get_catalog(hass)
    sources = hass.data[SOURCES_KEY]
    registry = er.async_get(hass)
    devices = {entry.entry_id: entry.title for entry in hass.config_entries.async_entries(DOMAIN)}

    def lookup(field_id):
        return registry.async_get_entity_id("sensor", DOMAIN, "api_" + field_id)

    entity_ids = {f["id"]: lookup(f["id"]) or sources.entity_hints.get(f["id"])
                  for source in sources.sources.values() for f in source["fields"]}
    occupied = set(registry.entities) | set(hass.states.async_entity_ids())
    return catalog, sources, devices, entity_ids, occupied, lookup


def _plan(hass, msg):
    catalog, sources, devices, entity_ids, occupied, lookup = _context(hass)
    bundle = parse_bundle(msg["document"])
    return plan_import(bundle, catalog.data, devices, entity_ids, occupied, lookup,
                       msg.get("entities", {}), msg.get("devices", {}),
                       [catalog.rotation_revision, sources.revision])


def _error(connection, msg, error):
    # Never echo exception details from malformed raw values or storage.
    connection.send_error(msg["id"], "configuration_error", str(error) if
                          isinstance(error, (ValueError, HomeAssistantError)) else
                          "Invalid configuration or mappings.")


@websocket_api.websocket_command({"type": "orbdeck/editor/configuration/export"})
@websocket_api.require_admin
@callback
def _export(hass, connection, msg):
    try:
        catalog, _, devices, entity_ids, _, _ = _context(hass)
        bundle = export_bundle(catalog.data, devices, entity_ids)
    except (ValueError, TypeError, OverflowError, RecursionError) as err:
        _error(connection, msg, err)
    else:
        connection.send_result(msg["id"], bundle)


_MAPPING = {
    vol.Required("document"): vol.All(str, vol.Length(max=MAX_BYTES)),
    vol.Optional("entities"): vol.All(dict, vol.Length(max=500)),
    vol.Optional("devices"): vol.All(dict, vol.Length(max=MAX_DEVICES)),
}


@websocket_api.websocket_command({"type": "orbdeck/editor/configuration/preview", **_MAPPING})
@websocket_api.require_admin
@callback
def _preview(hass, connection, msg):
    try:
        _, preview = _plan(hass, msg)
    except (ValueError, TypeError, OverflowError, RecursionError, KeyError) as err:
        _error(connection, msg, err)
    else:
        connection.send_result(msg["id"], preview)


@websocket_api.websocket_command({
    "type": "orbdeck/editor/configuration/apply", **_MAPPING,
    vol.Required("token"): vol.All(str, vol.Length(min=64, max=64)),
    vol.Required("confirm"): bool,
})
@websocket_api.require_admin
@websocket_api.async_response
async def _apply(hass, connection, msg):
    catalog = get_catalog(hass)
    sources = hass.data[SOURCES_KEY]
    if msg["confirm"] is not True:
        connection.send_error(msg["id"], "confirmation_required", "Confirm the import preview.")
        return
    try:
        async with catalog.lock:
            data, preview = _plan(hass, msg)
            if preview["token"] != msg["token"]:
                connection.send_error(msg["id"], "conflict",
                                      "Configuration or mappings changed. Review a new preview.")
                return
            changed_sources = data["api_sources"] != sources.sources
            refresh_failed = await catalog._publish_rotations(
                data, sources.publish_import if changed_sources else None)
    except (ValueError, TypeError, OverflowError, RecursionError, KeyError, HomeAssistantError) as err:
        _error(connection, msg, err)
    else:
        if refresh_failed:
            preview["warning"] = "Configuration saved, but API sensor setup failed. Restart Home Assistant and check the sources."
        connection.send_result(msg["id"], preview)


def register_bundle_commands(hass):
    for command in (_export, _preview, _apply):
        websocket_api.async_register_command(hass, command)
