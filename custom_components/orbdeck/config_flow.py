"""Configure OrbDeck devices and their five widget slots."""

import probatio as vol

from homeassistant import config_entries, data_entry_flow
from homeassistant.helpers import selector

from .const import COLORS, CONF_PREFIX, CONF_SLOTS, DOMAIN, KINDS, REQUIRED_ACTIONS, GRAPH_PERIODS, DEFAULT_GRAPH_MINUTES, WEATHER_PERIODS, DATE_LANGUAGES, WIDGET_ICONS
from .options import EMPTY_MODES, normalize_slot, native_form_values, valid_spanning_scene
from .colors import rgb_array
from .countdown_widget import COUNTDOWN_SOURCES, COUNTDOWN_UNITS
from .text_format import TEXT_ALIGNMENTS, TEXT_SIZES, TEXT_LINES, MARQUEE_MODES, MARQUEE_SPEEDS
from .scenes import MAX_SCENES, new_scene_id, scene_name_error
from .catalog import get_catalog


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


def _color_selector():
    return selector.ColorRGBSelector()


def _rule_selector(status):
    color = {"selector": _color_selector(), "required": True, "default": rgb_array("amber")}
    if status:
        fields = {
            "state": {"selector": selector.TextSelector(), "required": True, "label": "HA state"},
            "text": {"selector": selector.TextSelector(), "label": "Display text"},
            "color": color,
        }
    else:
        fields = {
            "threshold": {
                "selector": selector.NumberSelector({"mode": "box", "step": "any"}),
                "required": True, "label": "Threshold",
            },
            "color": color,
        }
    return selector.ObjectSelector({
        "multiple": True,
        "fields": fields,
        "translation_key": "status_rule" if status else "threshold_rule",
        "label_field": "state" if status else "threshold",
        "description_field": "color",
    })


def _slot_schema(values):
    active = {"field": "kind", "operator": "not_eq", "value": "disabled"}
    entity_based = {"field": "kind", "operator": "in", "value": ["sensor", "gauge", "progress", "status", "graph", "weather", "calendar", "large", "span_progress", "span_text", "span_value", "span_graph", "text", "countdown"]}
    unit_based = {"field": "kind", "operator": "in", "value": ["sensor", "gauge", "progress", "status", "graph", "weather", "large", "span_graph"]}
    numeric = {"field": "kind", "operator": "in", "value": ["sensor", "gauge", "progress", "graph", "weather", "large", "span_progress", "span_value", "span_graph"]}
    ranged = {"field": "kind", "operator": "in", "value": ["gauge", "progress", "graph", "span_progress", "span_graph"]}
    graph = {"field": "kind", "operator": "in", "value": ["graph", "span_graph"]}
    status = {"field": "kind", "value": "status"}
    required = data_entry_flow.Required
    optional = data_entry_flow.Optional
    entity = (
        optional("entity_id", default=values["entity_id"], visible=entity_based)
        if values.get("entity_id")
        else optional("entity_id", visible=entity_based)
    )
    return vol.Schema({
        vol.Required("kind", default=values.get("kind", "disabled")):
            selector.SelectSelector({"options": list(KINDS), "translation_key": "kind"}),
        entity: selector.EntitySelector(),
        required("icon", default=values.get("icon", "none"), visible={"field": "kind", "value": "sensor"}):
            selector.SelectSelector({"options": [*WIDGET_ICONS, "mdi"], "translation_key": "widget_icon"}),
        (optional("mdi_icon", default=values["mdi_icon"], visible={"field": "icon", "value": "mdi"})
         if values.get("mdi_icon") else optional("mdi_icon", visible={"field": "icon", "value": "mdi"})):
            selector.IconSelector(),
        required("countdown_source", default=values.get("countdown_source", "timer"), visible={"field": "kind", "value": "countdown"}):
            selector.SelectSelector({"options": list(COUNTDOWN_SOURCES), "translation_key": "countdown_source"}),
        optional("countdown_target", default=values.get("countdown_target", ""), visible={"field": "kind", "value": "countdown"}): vol.All(str, vol.Length(max=40)),
        required("countdown_unit", default=values.get("countdown_unit", "seconds"), visible={"field": "kind", "value": "countdown"}):
            selector.SelectSelector({"options": list(COUNTDOWN_UNITS), "translation_key": "countdown_unit"}),
        required("text_alignment", default=values.get("text_alignment", "center"), visible={"field": "kind", "operator": "in", "value": ["text", "span_text"]}):
            selector.SelectSelector({"options": list(TEXT_ALIGNMENTS), "translation_key": "text_alignment"}),
        required("text_size", default=values.get("text_size", "auto"), visible={"field": "kind", "value": "text"}):
            selector.SelectSelector({"options": list(TEXT_SIZES), "translation_key": "text_size"}),
        required("text_max_lines", default=values.get("text_max_lines", "4"), visible={"field": "kind", "value": "text"}):
            selector.SelectSelector({"options": list(TEXT_LINES), "translation_key": "text_max_lines"}),
        required("marquee_mode", default=values.get("marquee_mode", "auto"), visible={"field": "kind", "value": "span_text"}):
            selector.SelectSelector({"options": list(MARQUEE_MODES), "translation_key": "marquee_mode"}),
        required("marquee_speed", default=values.get("marquee_speed", "normal"), visible={"field": "kind", "value": "span_text"}):
            selector.SelectSelector({"options": list(MARQUEE_SPEEDS), "translation_key": "marquee_speed"}),
        required("clock_timezone", default=values.get("clock_timezone", "local"), visible={"field": "kind", "value": "analog"}): str,
        required("clock_seconds", default=values.get("clock_seconds", True), visible={"field": "kind", "value": "analog"}): bool,
        required("date_view", default=values.get("date_view", "full"), visible={"field": "kind", "value": "date"}):
            selector.SelectSelector({"options": ["full", "month"], "translation_key": "date_view"}),
        required("calendar_view", default=values.get("calendar_view", "next"), visible={"field": "kind", "value": "calendar"}):
            selector.SelectSelector({"options": ["next", "countdown", "agenda", "count"], "translation_key": "calendar_view"}),
        required("calendar_period", default=values.get("calendar_period", "today"), visible={"field": "kind", "value": "calendar"}):
            selector.SelectSelector({"options": ["today", "tomorrow", "week"], "translation_key": "calendar_period"}),
        required("date_language", default=values.get("date_language", "auto"), visible={"field": "kind", "value": "date"}):
            selector.SelectSelector({"options": list(DATE_LANGUAGES), "translation_key": "date_language"}),
        required("weather_period", default=values.get("weather_period", "current"), visible={"field": "kind", "value": "weather"}):
            selector.SelectSelector({"options": list(WEATHER_PERIODS), "translation_key": "weather_period"}),
        optional("label", default=values.get("label", ""), visible={**entity_based, "value": [*entity_based["value"], "analog"]}): vol.All(str, vol.Length(max=32)),
        optional("unit", default=values.get("unit", ""), visible=unit_based): vol.All(str, vol.Length(max=7)),
        required("color", default=values.get("color", rgb_array("teal")), visible=active): _color_selector(),
        required("empty_mode", default=values.get("empty_mode", "no_data"),
                 visible={"field": "kind", "value": "disabled"}):
            selector.SelectSelector({"options": list(EMPTY_MODES), "translation_key": "empty_mode"}),
        optional("empty_text", default=values.get("empty_text", ""),
                 visible={"field": "kind", "value": "disabled"}): vol.All(str, vol.Length(max=8)),
        required("decimals", default=values.get("decimals", 1), visible=numeric): selector.NumberSelector({"mode": "box", "min": 0, "max": 4, "step": 1}),
        required("minimum", default=values.get("minimum", 0.0), visible=ranged): selector.NumberSelector({"mode": "box", "step": "any"}),
        required("maximum", default=values.get("maximum", 100.0), visible=ranged): selector.NumberSelector({"mode": "box", "step": "any"}),
        required("graph_auto_scale", default=values.get("graph_auto_scale", True), visible=graph): bool,
        required("graph_minutes", default=values.get("graph_minutes", DEFAULT_GRAPH_MINUTES), visible=graph): vol.In(list(GRAPH_PERIODS)),
        optional("threshold_rules", default=values.get("threshold_rules", []), visible=numeric): _rule_selector(False),
        optional("status_rules", default=values.get("status_rules", []), visible=status): _rule_selector(True),
    })


class OrbDeckOptionsFlow(config_entries.OptionsFlowWithReload):
    """Manage named layouts and edit each in one expandable form."""

    async def async_step_init(self, user_input=None):
        self._catalog = get_catalog(self.hass)
        self._scenes = self._catalog.scenes
        self._revision = self._catalog.revision
        return self.async_show_menu(
            step_id="init", menu_options=["edit", "new", "duplicate", "delete"]
        )

    def _scene_picker(self, step_id):
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema({
                vol.Required("scene_id"): vol.In({
                    key: scene["name"] for key, scene in self._scenes.items()
                })
            }),
        )

    async def async_step_edit(self, user_input=None):
        if user_input is None:
            return self._scene_picker("edit")
        self._scene_id = user_input["scene_id"]
        self._draft = self._scenes[self._scene_id]
        return await self.async_step_layout()

    async def async_step_new(self, user_input=None):
        if len(self._scenes) >= MAX_SCENES:
            return self.async_abort(reason="scene_limit")
        self._scene_id = new_scene_id()
        self._draft = {"name": "", "slots": {}}
        return await self.async_step_layout()

    async def async_step_duplicate(self, user_input=None):
        if len(self._scenes) >= MAX_SCENES:
            return self.async_abort(reason="scene_limit")
        if user_input is None:
            return self._scene_picker("duplicate")
        source = self._scenes[user_input["scene_id"]]
        self._scene_id = new_scene_id()
        self._draft = {"name": "", "slots": source["slots"]}
        return await self.async_step_layout()

    async def async_step_delete(self, user_input=None):
        if len(self._scenes) <= 1:
            return self.async_abort(reason="last_scene")
        if user_input is None:
            return self._scene_picker("delete")
        self._scene_id = user_input["scene_id"]
        return await self.async_step_confirm_delete()

    async def async_step_confirm_delete(self, user_input=None):
        if user_input is not None:
            if not user_input["confirm"]:
                return self.async_abort(reason="delete_cancelled")
            self._scenes.pop(self._scene_id)
            return await self._save()
        return self.async_show_form(
            step_id="confirm_delete",
            description_placeholders={"name": self._scenes[self._scene_id]["name"]},
            data_schema=vol.Schema({vol.Required("confirm", default=False): bool}),
        )

    async def _save(self):
        try:
            await self._catalog.replace(self._scenes, self._revision)
        except ValueError:
            return self.async_abort(reason="catalog_conflict")
        return self.async_create_entry(title="", data=dict(self.config_entry.options))

    async def async_step_layout(self, user_input=None):
        slots = self._draft["slots"]
        name = self._draft["name"]
        values = {f"orb_{i}": native_form_values(slots.get(str(i), {})) for i in range(1, 6)}
        errors = {}
        if user_input is not None:
            name = user_input["name"].strip()
            if error := scene_name_error(name, self._scenes, self._scene_id):
                errors["name"] = error
            proposed = dict(slots)
            for i in range(1, 6):
                key = f"orb_{i}"
                if key not in user_input:
                    continue
                submitted = user_input[key]
                values[key] = submitted
                config, error = normalize_slot(submitted)
                if error:
                    errors[key] = error
                elif config is None:
                    proposed.pop(str(i), None)
                else:
                    proposed[str(i)] = config
            if not errors and not valid_spanning_scene(proposed):
                errors["base"] = "invalid_spanning_scene"
            if not errors:
                self._scenes[self._scene_id] = {"name": name, "slots": proposed}
                return await self._save()
        schema = {
            vol.Required("name", default=name): str,
            **{
                vol.Optional(key): data_entry_flow.section(
                    _slot_schema(value), {"collapsed": key not in errors}
                )
                for key, value in values.items()
            },
        }
        return self.async_show_form(
            step_id="layout", data_schema=vol.Schema(schema), errors=errors,
        )
