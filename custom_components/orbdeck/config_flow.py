"""Configure OrbDeck devices and their five widget slots."""

import math
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import selector

from .const import COLORS, CONF_PREFIX, CONF_SLOTS, DOMAIN, KINDS, REQUIRED_ACTIONS, GRAPH_PERIODS, DEFAULT_GRAPH_MINUTES
from .styles import valid_thresholds


def available_prefixes(hass):
    """Discover registered OrbDeck API action groups, not network hosts."""
    services = hass.services.async_services().get("esphome", {})
    suffix = "_set_widget_style"
    return sorted(
        name[:-len(suffix)] for name in services
        if name.endswith(suffix)
        and all(f"{name[:-len(suffix)]}_{action}" in services
                for action in REQUIRED_ACTIONS)
    )


class OrbDeckConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """One config entry per existing ESPHome action group."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        prefixes = available_prefixes(self.hass)
        if not prefixes:
            return self.async_abort(reason="no_devices")
        errors = {}
        if user_input is not None:
            prefix = user_input[CONF_PREFIX]
            if prefix not in prefixes:
                errors["base"] = "no_devices"
            else:
                await self.async_set_unique_id(prefix)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"OrbDeck ({prefix})", data={CONF_PREFIX: prefix}
                )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_PREFIX): vol.In(prefixes)}),
            errors=errors,
        )

    @staticmethod
    def async_get_options_flow(config_entry):
        return OrbDeckOptionsFlow()


class OrbDeckOptionsFlow(config_entries.OptionsFlowWithReload):
    """Select an orb and persist its binding in Home Assistant."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            self._slot = str(user_input["slot"])
            return await self.async_step_widget()
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required("slot", default="1"): vol.In(
                    {str(i): f"Orb {i}" for i in range(1, 6)}
                )
            }),
        )

    async def async_step_widget(self, user_input=None):
        slots = dict(self.config_entry.options.get(CONF_SLOTS, {}))
        previous = slots.get(self._slot, {})
        errors = {}
        if user_input is not None:
            kind = user_input["kind"]
            if kind == "disabled":
                slots.pop(self._slot, None)
                return self.async_create_entry(title="", data={
                    **self.config_entry.options, CONF_SLOTS: slots
                })
            if not user_input.get("entity_id"):
                errors["entity_id"] = "entity_required"
            elif (kind in ("gauge", "progress") or
                  (kind == "graph" and not user_input.get("graph_auto_scale", True))) and (
                not math.isfinite(user_input["minimum"])
                or not math.isfinite(user_input["maximum"])
                or not user_input["maximum"] > user_input["minimum"]
                or not math.isfinite(user_input["maximum"] - user_input["minimum"])
            ):
                errors["maximum"] = "invalid_range"
            if not errors:
                self._widget = dict(user_input)
                if kind == "status":
                    return await self.async_step_status_style()
                return await self.async_step_thresholds()
            previous = user_input
        schema = {
            vol.Required("kind", default=previous.get("kind", "sensor")): vol.In(KINDS),
            vol.Optional("entity_id"): selector.EntitySelector(),
            vol.Optional("label", default=previous.get("label", "")): vol.All(str, vol.Length(max=10)),
            vol.Optional("unit", default=previous.get("unit", "")): vol.All(str, vol.Length(max=7)),
            vol.Required("color", default=previous.get("color", "teal")): vol.In(COLORS),
            vol.Required("decimals", default=previous.get("decimals", 1)): vol.In([0, 1, 2, 3]),
            vol.Required("minimum", default=previous.get("minimum", 0.0)): vol.Coerce(float),
            vol.Required("maximum", default=previous.get("maximum", 100.0)): vol.Coerce(float),
            vol.Required("graph_auto_scale", default=previous.get("graph_auto_scale", True)): bool,
            vol.Required("graph_minutes", default=previous.get("graph_minutes", DEFAULT_GRAPH_MINUTES)): vol.In(list(GRAPH_PERIODS)),
        }
        return self.async_show_form(
            step_id="widget",
            description_placeholders={"slot": self._slot},
            data_schema=self.add_suggested_values_to_schema(vol.Schema(schema), previous),
            errors=errors,
        )


    def _save_widget(self, extra):
        slots = dict(self.config_entry.options.get(CONF_SLOTS, {}))
        slots[self._slot] = {**self._widget, **extra}
        return self.async_create_entry(title="", data={
            **self.config_entry.options, CONF_SLOTS: slots
        })

    async def async_step_thresholds(self, user_input=None):
        """Configure optional low, medium and high color bands."""
        previous = self.config_entry.options.get(CONF_SLOTS, {}).get(self._slot, {})
        errors = {}
        if user_input is not None:
            if user_input["thresholds_enabled"] and not valid_thresholds(
                user_input["threshold_low"], user_input["threshold_high"]
            ):
                errors["threshold_high"] = "invalid_thresholds"
            else:
                return self._save_widget(user_input)
            previous = user_input
        schema = {
            vol.Required("thresholds_enabled", default=previous.get("thresholds_enabled", False)): bool,
            vol.Required("threshold_low", default=previous.get("threshold_low", 1000.0)): vol.Coerce(float),
            vol.Required("threshold_high", default=previous.get("threshold_high", 1500.0)): vol.Coerce(float),
            vol.Required("threshold_low_color", default=previous.get("threshold_low_color", "green")): vol.In(COLORS),
            vol.Required("threshold_mid_color", default=previous.get("threshold_mid_color", "amber")): vol.In(COLORS),
            vol.Required("threshold_high_color", default=previous.get("threshold_high_color", "red")): vol.In(COLORS),
        }
        return self.async_show_form(
            step_id="thresholds",
            data_schema=vol.Schema(schema),
            errors=errors,
        )

    async def async_step_status_style(self, user_input=None):
        """Map two raw entity states to independent text and colors."""
        previous = self.config_entry.options.get(CONF_SLOTS, {}).get(self._slot, {})
        errors = {}
        if user_input is not None:
            if user_input["status_mapping"]:
                first = user_input["status_on_state"].strip().casefold()
                second = user_input["status_off_state"].strip().casefold()
                if not first or not second or first == second:
                    errors["status_off_state"] = "invalid_status_states"
                elif first in ("unknown", "unavailable") or second in ("unknown", "unavailable"):
                    errors["base"] = "reserved_status"
                else:
                    user_input["status_on_state"] = user_input["status_on_state"].strip()
                    user_input["status_off_state"] = user_input["status_off_state"].strip()
            if not errors:
                return self._save_widget(user_input)
            previous = user_input
        schema = {
            vol.Required("status_mapping", default=previous.get("status_mapping", False)): bool,
            vol.Required("status_on_state", default=previous.get("status_on_state", "on")): vol.All(str, vol.Length(min=1, max=64)),
            vol.Optional("status_on_text", default=previous.get("status_on_text", "ONLINE")): vol.All(str, vol.Length(max=8)),
            vol.Required("status_on_color", default=previous.get("status_on_color", "green")): vol.In(COLORS),
            vol.Required("status_off_state", default=previous.get("status_off_state", "off")): vol.All(str, vol.Length(min=1, max=64)),
            vol.Optional("status_off_text", default=previous.get("status_off_text", "OFFLINE")): vol.All(str, vol.Length(max=8)),
            vol.Required("status_off_color", default=previous.get("status_off_color", "red")): vol.In(COLORS),
        }
        return self.async_show_form(
            step_id="status_style",
            data_schema=vol.Schema(schema),
            errors=errors,
        )
