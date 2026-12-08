"""Configure OrbDeck devices and their five widget slots."""

import math
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import selector

from .const import COLORS, CONF_PREFIX, CONF_SLOTS, DOMAIN, KINDS, REQUIRED_ACTIONS, GRAPH_PERIODS, DEFAULT_GRAPH_MINUTES
from .styles import MAX_STYLE_RULES, get_style_rules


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
        previous = dict(slots.get(self._slot, {}))
        base, rules = get_style_rules(previous)
        previous["color"] = base
        previous["rule_count"] = len(rules)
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
                self._rule_count = self._widget.pop("rule_count")
                self._previous_rules = (
                    rules if (kind == "status") == (previous.get("kind") == "status") else []
                )
                if not self._rule_count:
                    return self._save_widget([])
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
            vol.Required("rule_count", default=previous.get("rule_count", 0)): vol.In(list(range(MAX_STYLE_RULES + 1))),
        }
        return self.async_show_form(
            step_id="widget",
            description_placeholders={"slot": self._slot},
            data_schema=self.add_suggested_values_to_schema(vol.Schema(schema), previous),
            errors=errors,
        )


    def _save_widget(self, rules):
        slots = dict(self.config_entry.options.get(CONF_SLOTS, {}))
        slots[self._slot] = {**self._widget, "style_rules": rules}
        return self.async_create_entry(title="", data={
            **self.config_entry.options, CONF_SLOTS: slots
        })

    async def async_step_thresholds(self, user_input=None):
        """One form with exactly the selected number of numeric rules."""
        errors = {}
        if user_input is not None:
            rules = []
            seen = set()
            for i in range(1, self._rule_count + 1):
                key = f"threshold_{i}"
                value = user_input[key]
                if not math.isfinite(value):
                    errors[key] = "invalid_thresholds"
                elif value in seen:
                    errors[key] = "duplicate_threshold"
                seen.add(value)
                rules.append({"threshold": value, "color": user_input[f"color_{i}"]})
            if not errors:
                return self._save_widget(sorted(rules, key=lambda rule: rule["threshold"]))
        schema = {}
        for i in range(1, self._rule_count + 1):
            old = self._previous_rules[i - 1] if i <= len(self._previous_rules) else {}
            key = f"threshold_{i}"
            if user_input is not None:
                marker = vol.Required(key, default=user_input[key])
            elif "threshold" in old:
                marker = vol.Required(key, default=old["threshold"])
            else:
                marker = vol.Required(key)
            schema[marker] = vol.Coerce(float)
            color = user_input[f"color_{i}"] if user_input is not None else old.get("color", "amber" if i == 1 else "red")
            schema[vol.Required(f"color_{i}", default=color)] = vol.In(COLORS)
        return self.async_show_form(
            step_id="thresholds", data_schema=vol.Schema(schema), errors=errors,
        )

    async def async_step_status_style(self, user_input=None):
        """One form with exactly the selected number of raw-state mappings."""
        errors = {}
        if user_input is not None:
            rules = []
            seen = set()
            for i in range(1, self._rule_count + 1):
                key = f"state_{i}"
                state = user_input[key].strip()
                folded = state.casefold()
                if not folded:
                    errors[key] = "invalid_status_states"
                elif folded in ("unknown", "unavailable"):
                    errors[key] = "reserved_status"
                elif folded in seen:
                    errors[key] = "invalid_status_states"
                seen.add(folded)
                rules.append({
                    "state": state, "text": user_input.get(f"text_{i}", "").strip(),
                    "color": user_input[f"color_{i}"],
                })
            if not errors:
                return self._save_widget(rules)
        schema = {}
        for i in range(1, self._rule_count + 1):
            old = self._previous_rules[i - 1] if i <= len(self._previous_rules) else {}
            key = f"state_{i}"
            if user_input is not None:
                marker = vol.Required(key, default=user_input[key])
            elif "state" in old:
                marker = vol.Required(key, default=old["state"])
            elif i <= 2:
                marker = vol.Required(key, default="on" if i == 1 else "off")
            else:
                marker = vol.Required(key)
            schema[marker] = vol.All(str, vol.Length(min=1, max=64))
            text = (user_input.get(f"text_{i}", "") if user_input is not None
                    else old.get("text", "ONLINE" if i == 1 else "OFFLINE" if i == 2 else ""))
            color = (user_input[f"color_{i}"] if user_input is not None
                     else old.get("color", "green" if i == 1 else "red"))
            schema[vol.Optional(f"text_{i}", default=text)] = vol.All(str, vol.Length(max=8))
            schema[vol.Required(f"color_{i}", default=color)] = vol.In(COLORS)
        return self.async_show_form(
            step_id="status_style", data_schema=vol.Schema(schema), errors=errors,
        )
