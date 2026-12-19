"""Local, admin-only visual editor panel and WebSocket API."""

from pathlib import Path
import re
import logging
import probatio as vol

from homeassistant.components import frontend, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.panel_custom import async_register_panel
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, GRAPH_PERIODS
from .history import async_graph_history
from .weather import async_daily_forecast
from .calendar_widget import async_calendar_view, CALENDAR_PERIODS
from .editor_data import delete_layout, import_scene_draft, save_layout
from .rotation import CLOCK_STEP, MAX_STEPS, MIN_DURATION, MAX_DURATION
from .options import slot_form_values
from .mdi_icons import mdi_bitmap, is_mdi_name
from .catalog import get_catalog

VERSION = "1.0.0-beta.14"
_LOGGER = logging.getLogger(__name__)


@websocket_api.websocket_command({"type": "orbdeck/editor/list"})
@websocket_api.require_admin
@callback
def _list(hass, connection, msg):
    connection.send_result(msg["id"], [
        {"id": entry.entry_id, "title": entry.title}
        for entry in hass.config_entries.async_entries(DOMAIN)
    ])


@websocket_api.websocket_command({
    "type": "orbdeck/editor/load",
    vol.Optional("entry_id"): str,
})
@websocket_api.require_admin
@callback
def _load(hass, connection, msg):
    catalog = get_catalog(hass)
    connection.send_result(msg["id"], {
        "revision": catalog.revision,
        "scenes": [
            {"id": key, "name": scene["name"], "slots": {
                str(i): slot_form_values(scene["slots"].get(str(i), {}))
                for i in range(1, 6)
            }}
            for key, scene in catalog.scenes.items()
        ],
    })


@websocket_api.websocket_command({
    "type": "orbdeck/editor/save",
    vol.Optional("entry_id"): str,
    vol.Required("revision"): str,
    vol.Required("scene_id"): vol.Any(None, str),
    vol.Required("name"): str,
    vol.Required("slots"): dict,
})
@websocket_api.require_admin
@websocket_api.async_response
async def _save(hass, connection, msg):
    catalog = get_catalog(hass)
    if catalog.revision != msg["revision"]:
        connection.send_error(msg["id"], "conflict", "Configuration changed. Reload the editor before saving.")
        return
    try:
        options, scene_id = save_layout({"scenes": catalog.scenes}, msg["scene_id"], msg["name"], msg["slots"])
        await catalog.replace(options["scenes"], msg["revision"])
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "storage_error", str(err))
        return
    except (ValueError, TypeError, OverflowError) as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    connection.send_result(msg["id"], {"scene_id": scene_id})


@websocket_api.websocket_command({
    "type": "orbdeck/editor/import",
    vol.Required("revision"): str,
    vol.Required("document"): str,
})
@websocket_api.require_admin
@callback
def _import(hass, connection, msg):
    catalog = get_catalog(hass)
    if catalog.revision != msg["revision"]:
        connection.send_error(msg["id"], "conflict", "Configuration changed. Reload the editor before importing.")
        return
    try:
        draft = import_scene_draft(catalog.scenes, msg["document"])
    except (ValueError, TypeError, OverflowError) as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    connection.send_result(msg["id"], draft)


@websocket_api.websocket_command({
    "type": "orbdeck/editor/delete",
    vol.Required("revision"): str,
    vol.Required("scene_id"): str,
})
@websocket_api.require_admin
@websocket_api.async_response
async def _delete(hass, connection, msg):
    catalog = get_catalog(hass)
    if catalog.revision != msg["revision"]:
        connection.send_error(msg["id"], "conflict", "Configuration changed. Reload the editor before deleting.")
        return
    try:
        scenes = delete_layout(catalog.scenes, msg["scene_id"])
        await catalog.replace(scenes, msg["revision"])
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "storage_error", str(err))
        return
    except ValueError as err:
        messages = {
            "last_scene": "At least one scene must remain.",
            "unknown_scene": "Scene no longer exists. Reload the editor.",
            "catalog_conflict": "Configuration changed. Reload the editor before deleting.",
        }
        connection.send_error(msg["id"], str(err), messages.get(str(err), "Could not delete scene."))
        return
    connection.send_result(msg["id"], {"scene_id": next(iter(scenes))})


@websocket_api.websocket_command({
    "type": "orbdeck/editor/mdi",
    vol.Required("name"): str,
})
@websocket_api.require_admin
@callback
def _mdi(hass, connection, msg):
    """Serve the exact trusted bitmap sent to the device, never an SVG or URL."""
    name = msg["name"]
    if not is_mdi_name(name):
        connection.send_error(msg["id"], "invalid_format", "Invalid MDI icon name")
        return
    connection.send_result(msg["id"], {"samples": mdi_bitmap(name)})


@websocket_api.websocket_command({
    "type": "orbdeck/editor/history",
    vol.Required("entity_id"): str,
    vol.Required("minutes"): vol.In(list(GRAPH_PERIODS)),
})
@websocket_api.require_admin
@websocket_api.async_response
async def _history(hass, connection, msg):
    """Read the same bounded raw history used by the device dispatcher."""
    entity_id = msg["entity_id"]
    if len(entity_id) > 255 or not re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]+", entity_id):
        connection.send_error(msg["id"], "invalid_format", "Invalid entity ID")
        return
    samples = await async_graph_history(hass, entity_id, msg["minutes"])
    connection.send_result(msg["id"], {"samples": samples})


@websocket_api.websocket_command({
    "type": "orbdeck/editor/forecast",
    vol.Required("entity_id"): str,
})
@websocket_api.require_admin
@websocket_api.async_response
async def _forecast(hass, connection, msg):
    entity = msg["entity_id"]
    if len(entity) > 255 or not re.fullmatch(r"weather\.[a-z0-9_]+", entity):
        connection.send_error(msg["id"], "invalid_format", "Invalid weather entity")
        return
    connection.send_result(msg["id"], await async_daily_forecast(hass, entity))


@websocket_api.websocket_command({
    "type": "orbdeck/editor/calendar",
    vol.Required("entity_id"): str,
    vol.Required("view"): vol.In(("countdown", "agenda", "count")),
    vol.Required("period"): vol.In(CALENDAR_PERIODS),
    vol.Required("label"): str,
})
@websocket_api.require_admin
@websocket_api.async_response
async def _calendar(hass, connection, msg):
    entity = msg["entity_id"]
    if len(entity) > 255 or not re.fullmatch(r"calendar\.[a-z0-9_]+", entity) or len(msg["label"]) > 10:
        connection.send_error(msg["id"], "invalid_format", "Invalid calendar configuration")
        return
    connection.send_result(msg["id"], await async_calendar_view(hass, entity, msg["view"], msg["period"], msg["label"]))


def rotation_snapshot(hass):
    catalog = get_catalog(hass)
    return {
        "revision": catalog.rotation_revision,
        "scenes": [{"id": key, "name": scene["name"]} for key, scene in catalog.scenes.items()],
        "rotations": [{"id": key, **rotation} for key, rotation in catalog.rotations.items()],
        "devices": [{"id": e.entry_id, "title": e.title, "rotation_id": catalog.assigned_rotation(e.entry_id)}
                    for e in hass.config_entries.async_entries(DOMAIN)],
        "clock_step": CLOCK_STEP, "max_steps": MAX_STEPS,
        "min_duration": MIN_DURATION, "max_duration": MAX_DURATION,
    }


@websocket_api.websocket_command({"type": "orbdeck/editor/rotation/load"})
@websocket_api.require_admin
@callback
def _rotation_load(hass, connection, msg):
    connection.send_result(msg["id"], rotation_snapshot(hass))


@websocket_api.websocket_command({
    "type": "orbdeck/editor/rotation/save",
    vol.Required("revision"): str,
    vol.Required("rotation_id"): vol.Any(None, str),
    vol.Required("name"): str,
    vol.Required("steps"): list,
})
@websocket_api.require_admin
@websocket_api.async_response
async def _rotation_save(hass, connection, msg):
    try:
        key = await get_catalog(hass).save_rotation(msg["rotation_id"], msg["name"], msg["steps"], msg["revision"])
    except (ValueError, HomeAssistantError) as err:
        connection.send_error(msg["id"], "rotation_error", str(err))
    else:
        connection.send_result(msg["id"], {**rotation_snapshot(hass), "rotation_id": key})


@websocket_api.websocket_command({
    "type": "orbdeck/editor/rotation/delete",
    vol.Required("revision"): str,
    vol.Required("rotation_id"): str,
})
@websocket_api.require_admin
@websocket_api.async_response
async def _rotation_delete(hass, connection, msg):
    try:
        await get_catalog(hass).delete_rotation(msg["rotation_id"], msg["revision"])
    except (ValueError, HomeAssistantError) as err:
        connection.send_error(msg["id"], "rotation_error", str(err))
    else:
        connection.send_result(msg["id"], rotation_snapshot(hass))


async def async_setup_editor(hass):
    """Register once per integration setup; never expose configuration files."""
    await hass.http.async_register_static_paths([
        StaticPathConfig("/orbdeck-editor-assets", str(Path(__file__).parent / "frontend"), False)
    ])
    frontend.add_extra_js_url(hass, f"/orbdeck-editor-assets/icons.js?v={VERSION}")
    for command in (_list, _load, _save, _import, _delete, _mdi, _history, _forecast, _calendar, _rotation_load, _rotation_save, _rotation_delete):
        websocket_api.async_register_command(hass, command)
    await async_register_panel(
        hass, frontend_url_path="orbdeck-editor",
        webcomponent_name="orbdeck-editor-panel",
        sidebar_title="OrbDeck Designer", sidebar_icon="orbdeck:logo",
        module_url=f"/orbdeck-editor-assets/editor.js?v={VERSION}",
        require_admin=True,
    )
