"""Native Home Assistant automation actions and live scene selectors."""
import probatio as vol

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_set_service_schema

from .const import DOMAIN
from .notifications import validate_id

SHOW = "show_notification"
DISMISS = "dismiss_notification"
DISMISS_ALL = "dismiss_all_notifications"

_DEVICE = {vol.Required("device_id"): str}
_SHOW_SCHEMA = vol.Schema({
    **_DEVICE,
    vol.Required("notification_id"): str,
    vol.Required("content_type", default="text"): vol.In(["text", "scene"]),
    vol.Optional("message"): cv.string,
    vol.Optional("scene"): str,
    vol.Optional("color", default="amber"): vol.Any(str, list, tuple),
    vol.Optional("duration", default=60): vol.Any(int, float),
    vol.Optional("priority", default="normal"): vol.In(["low", "normal", "high", "critical"]),
})
_DISMISS_SCHEMA = vol.Schema({**_DEVICE, vol.Required("notification_id"): str})
_DISMISS_ALL_SCHEMA = vol.Schema(_DEVICE)


def descriptions(scenes):
    """Use stable scene IDs as dropdown values, refreshing names after edits."""
    device = {"name": "Target device", "description": "Choose an OrbDeck companion device.",
              "required": True, "selector": {"device": {"filter": [{"integration": DOMAIN}]}}}
    identity = {"name": "Notification ID", "description": "1–64 letters, digits, dots, underscores or hyphens. Reuse an ID to replace it.",
                "required": True, "example": "printer_finished", "selector": {"text": {}}}
    return {
        SHOW: {"name": "Show notification", "description": "Temporarily display a text message or saved OrbDeck scene without changing the normal selection or rotation.",
               "fields": {
                   "device_id": device, "notification_id": identity,
                   "content_type": {"name": "Content type", "required": True, "default": "text",
                                    "selector": {"select": {"options": [
                                        {"label": "Text message", "value": "text"},
                                        {"label": "Widget scene", "value": "scene"}]}}},
                   "message": {"name": "Message", "description": "Text content only. 1–32 characters; longer than five scroll automatically. Supports Home Assistant templates (Jinja2) in YAML mode.",
                               "example": "DRUCK FERTIG", "selector": {"text": {"multiline": True}}},
                   "scene": {"name": "Widget scene", "description": "Scene content only. Select a saved layout.",
                             "selector": {"select": {"options": [
                                 {"label": scene["name"], "value": key}
                                 for key, scene in scenes.items()], "mode": "dropdown"}}},
                   "color": {"name": "Text color", "description": "Text content only; defaults to amber.",
                             "selector": {"color_rgb": {}}, "default": [255, 176, 48]},
                   "duration": {"name": "Duration", "description": "Seconds from creation; 0 means until dismissed (or HA restarts).",
                                "default": 60, "selector": {"number": {"min": 0, "max": 86400, "step": 1,
                                                                          "mode": "box", "unit_of_measurement": "s"}}},
                   "priority": {"name": "Priority", "default": "normal",
                                "selector": {"select": {"options": [
                                    {"label": "Low", "value": "low"}, {"label": "Normal", "value": "normal"},
                                    {"label": "High", "value": "high"}, {"label": "Critical", "value": "critical"}]}}},
               }},
        DISMISS: {"name": "Dismiss notification", "description": "Dismiss one notification by ID on the chosen OrbDeck.",
                  "fields": {"device_id": device, "notification_id": identity}},
        DISMISS_ALL: {"name": "Dismiss all notifications", "description": "Dismiss all notifications on the chosen OrbDeck; keep normal rotation and selection.",
                      "fields": {"device_id": device}},
    }


def async_setup_notification_services(hass, catalog):
    """Register actions once for all loaded devices, not one action per device."""
    async def dispatcher_for(call):
        # Match the explicitly selected integration-owned device. Never broadcast.
        if call.context.user_id:
            user = await hass.auth.async_get_user(call.context.user_id)
            if user is None or not user.is_admin:
                raise HomeAssistantError("OrbDeck notification actions require an administrator")
        device = dr.async_get(hass).async_get(call.data["device_id"])
        if device is None:
            raise HomeAssistantError("Unknown OrbDeck device")
        matches = [entry.runtime_data for entry in hass.config_entries.async_loaded_entries(DOMAIN)
                   if (DOMAIN, entry.runtime_data.prefix) in device.identifiers]
        if len(matches) != 1:
            raise HomeAssistantError("Choose one loaded OrbDeck companion device")
        return matches[0]

    async def show(call):
        dispatcher = await dispatcher_for(call)
        await dispatcher.show_notification(**{key: value for key, value in call.data.items()
                                               if key != "device_id"})

    async def dismiss(call):
        dispatcher = await dispatcher_for(call)
        try:
            identity = validate_id(call.data["notification_id"])
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err
        await dispatcher.dismiss_notification(identity)

    async def dismiss_all(call):
        dispatcher = await dispatcher_for(call)
        await dispatcher.dismiss_notification()

    hass.services.async_register(DOMAIN, SHOW, show, schema=_SHOW_SCHEMA)
    hass.services.async_register(DOMAIN, DISMISS, dismiss, schema=_DISMISS_SCHEMA)
    hass.services.async_register(DOMAIN, DISMISS_ALL, dismiss_all, schema=_DISMISS_ALL_SCHEMA)

    def update_descriptions():
        for name, description in descriptions(catalog.scenes).items():
            async_set_service_schema(hass, DOMAIN, name, description)

    catalog.on_change = update_descriptions
    update_descriptions()
