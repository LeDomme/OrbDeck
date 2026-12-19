"""Select a named HA-side layout without changing the firmware's base clock."""

from homeassistant.components.select import SelectEntity
from homeassistant.helpers.restore_state import RestoreEntity

from .catalog import get_catalog
from .rotation_library import NO_ROTATION
from homeassistant.exceptions import HomeAssistantError


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([OrbDeckSceneSelect(entry), OrbDeckRotationSelect(entry)])


class OrbDeckSceneSelect(SelectEntity, RestoreEntity):
    _attr_should_poll = False
    _attr_icon = "mdi:view-dashboard-outline"

    def __init__(self, entry):
        self._dispatcher = entry.runtime_data
        self._entry_id = entry.entry_id
        self._attr_device_info = self._dispatcher.device_info
        self._attr_unique_id = f"{entry.entry_id}_widget_scene"
        self._attr_has_entity_name = True
        self._attr_translation_key = "widget_scene"

    @property
    def options(self):
        return self._dispatcher.scene_names

    @property
    def current_option(self):
        return self._dispatcher.selected_scene

    @property
    def extra_state_attributes(self):
        return {"scene_id": self._dispatcher.scene_id, "shared_catalog": True}

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(self._dispatcher.add_state_listener(self.async_write_ha_state))
        previous = await self.async_get_last_state()
        if previous is not None:
            scene_id = previous.attributes.get("scene_id")
            if not previous.attributes.get("shared_catalog"):
                scene_id = get_catalog(self.hass).legacy_id(self._entry_id, scene_id)
            await self._dispatcher.restore_scene(scene_id)

    async def async_select_option(self, option):
        try:
            await self._dispatcher.select_scene(option)
        finally:
            self.async_write_ha_state()


class OrbDeckRotationSelect(SelectEntity):
    """Persist assignment by ID in the shared catalog, not by visible name."""
    _attr_should_poll = False
    _attr_icon = "mdi:repeat"

    def __init__(self, entry):
        self._dispatcher = entry.runtime_data
        self._entry_id = entry.entry_id
        self._attr_device_info = self._dispatcher.device_info
        self._attr_unique_id = f"{entry.entry_id}_rotation"
        self._attr_has_entity_name = True
        self._attr_translation_key = "rotation"

    @property
    def options(self):
        return [NO_ROTATION, *(r["name"] for r in get_catalog(self.hass).rotations.values())]

    @property
    def current_option(self):
        return get_catalog(self.hass).rotation_name(self._entry_id)

    @property
    def extra_state_attributes(self):
        return {"rotation_id": get_catalog(self.hass).assigned_rotation(self._entry_id)}

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(self._dispatcher.add_state_listener(self.async_write_ha_state))

    async def async_select_option(self, option):
        catalog = get_catalog(self.hass)
        revision = catalog.rotation_revision
        key = next((key for key, r in catalog.rotations.items() if r["name"] == option), None)
        if key is None and option != NO_ROTATION:
            raise HomeAssistantError("Unknown rotation")
        try:
            await catalog.assign_rotation(self._entry_id, key, revision)
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err
        finally:
            self.async_write_ha_state()
