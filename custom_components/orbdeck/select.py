"""Select a named HA-side layout without changing the firmware's base clock."""

from homeassistant.components.select import SelectEntity
from homeassistant.helpers.restore_state import RestoreEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([OrbDeckSceneSelect(entry)])


class OrbDeckSceneSelect(SelectEntity, RestoreEntity):
    _attr_should_poll = False
    _attr_icon = "mdi:view-dashboard-outline"

    def __init__(self, entry):
        self._dispatcher = entry.runtime_data
        self._attr_device_info = self._dispatcher.device_info
        self._attr_unique_id = f"{entry.entry_id}_widget_scene"
        self._attr_name = f"{entry.title} Widget scene"

    @property
    def options(self):
        return self._dispatcher.scene_names

    @property
    def current_option(self):
        return self._dispatcher.selected_scene

    @property
    def extra_state_attributes(self):
        return {"scene_id": self._dispatcher.scene_id}

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(self._dispatcher.add_state_listener(self.async_write_ha_state))
        previous = await self.async_get_last_state()
        if previous is not None:
            await self._dispatcher.restore_scene(previous.attributes.get("scene_id"))

    async def async_select_option(self, option):
        try:
            await self._dispatcher.select_scene(option)
        finally:
            self.async_write_ha_state()
