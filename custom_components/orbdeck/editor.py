"""Local, admin-only visual editor panel and WebSocket API."""

from pathlib import Path
import probatio as vol

from homeassistant.components import frontend, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.panel_custom import async_register_panel
from homeassistant.core import callback

from .const import DOMAIN, CONF_PREFIX
from .editor_data import options_revision, save_layout
from .options import slot_form_values
from .scenes import load_scenes

VERSION = "0.3.0-beta.5"


def _entry(hass, entry_id):
    entry = hass.config_entries.async_get_entry(entry_id)
    return entry if entry is not None and entry.domain == DOMAIN else None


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
    vol.Required("entry_id"): str,
})
@websocket_api.require_admin
@callback
def _load(hass, connection, msg):
    entry = _entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "OrbDeck entry not found")
        return
    connection.send_result(msg["id"], {
        "revision": options_revision(entry.options),
        "extended_widgets": hass.services.has_service("esphome", f"{entry.data[CONF_PREFIX]}_set_empty_widget"),
        "scenes": [
            {"id": key, "name": scene["name"], "slots": {
                str(i): slot_form_values(scene["slots"].get(str(i), {}))
                for i in range(1, 6)
            }}
            for key, scene in load_scenes(entry.options).items()
        ],
    })


@websocket_api.websocket_command({
    "type": "orbdeck/editor/save",
    vol.Required("entry_id"): str,
    vol.Required("revision"): str,
    vol.Required("scene_id"): vol.Any(None, str),
    vol.Required("name"): str,
    vol.Required("slots"): dict,
})
@websocket_api.require_admin
@websocket_api.async_response
async def _save(hass, connection, msg):
    entry = _entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "OrbDeck entry not found")
        return
    if options_revision(entry.options) != msg["revision"]:
        connection.send_error(msg["id"], "conflict", "Configuration changed. Reload the editor before saving.")
        return
    try:
        options, scene_id = save_layout(entry.options, msg["scene_id"], msg["name"], msg["slots"])
    except (ValueError, TypeError, OverflowError) as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    changed = hass.config_entries.async_update_entry(entry, options=options)
    reloaded = await hass.config_entries.async_reload(entry.entry_id) if changed else True
    connection.send_result(msg["id"], {"scene_id": scene_id, "reloaded": reloaded})


async def async_setup_editor(hass):
    """Register once per integration setup; never expose configuration files."""
    await hass.http.async_register_static_paths([
        StaticPathConfig("/orbdeck-editor-assets", str(Path(__file__).parent / "frontend"), False)
    ])
    frontend.add_extra_js_url(hass, f"/orbdeck-editor-assets/icons.js?v={VERSION}")
    for command in (_list, _load, _save):
        websocket_api.async_register_command(hass, command)
    await async_register_panel(
        hass, frontend_url_path="orbdeck-editor",
        webcomponent_name="orbdeck-editor-panel",
        sidebar_title="OrbDeck", sidebar_icon="orbdeck:logo",
        module_url=f"/orbdeck-editor-assets/editor.js?v={VERSION}",
        require_admin=True,
    )
