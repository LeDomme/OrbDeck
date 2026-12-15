"""Admin-only WebSocket API. Header values are write-only."""
import probatio as vol
from homeassistant.components import websocket_api
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError

from .source_registry import SOURCES_KEY


@websocket_api.websocket_command({"type": "orbdeck/editor/sources/load"})
@websocket_api.require_admin
@callback
def _load(hass, connection, msg):
    connection.send_result(msg["id"], hass.data[SOURCES_KEY].snapshot())


@websocket_api.websocket_command({"type": "orbdeck/editor/sources/save",
                                  vol.Required("revision"): str,
                                  vol.Optional("source_id"): vol.Any(None, str),
                                  vol.Required("source"): dict})
@websocket_api.require_admin
@websocket_api.async_response
async def _save(hass, connection, msg):
    try:
        result = await hass.data[SOURCES_KEY].save(msg.get("source_id"), msg["source"], msg["revision"])
    except (ValueError, HomeAssistantError) as err:
        connection.send_error(msg["id"], "invalid_source", str(err))
    else:
        connection.send_result(msg["id"], result)


@websocket_api.websocket_command({"type": "orbdeck/editor/sources/delete",
                                  vol.Required("revision"): str,
                                  vol.Required("source_id"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def _delete(hass, connection, msg):
    try:
        result = await hass.data[SOURCES_KEY].delete(msg["source_id"], msg["revision"])
    except (ValueError, HomeAssistantError) as err:
        connection.send_error(msg["id"], "invalid_source", str(err))
    else:
        connection.send_result(msg["id"], result)


@websocket_api.websocket_command({"type": "orbdeck/editor/sources/test",
                                  vol.Optional("source_id"): vol.Any(None, str),
                                  vol.Required("source"): dict})
@websocket_api.require_admin
@websocket_api.async_response
async def _test(hass, connection, msg):
    try:
        result = await hass.data[SOURCES_KEY].test(msg.get("source_id"), msg["source"])
    except (ValueError, HomeAssistantError) as err:
        connection.send_error(msg["id"], "invalid_source", str(err))
    else:
        connection.send_result(msg["id"], result)


def register_source_commands(hass):
    for command in (_load, _save, _delete, _test):
        websocket_api.async_register_command(hass, command)
