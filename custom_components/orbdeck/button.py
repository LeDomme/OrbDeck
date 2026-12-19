"""Explicit scene activation controls; startup never overrides the base clock."""

from homeassistant.components.button import ButtonEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([
        OrbDeckButton(entry),
        ActivateSceneButton(entry),
    ])


class OrbDeckButton(ButtonEntity):
    _attr_should_poll = False

    def __init__(self, entry):
        self._dispatcher = entry.runtime_data
        self._attr_device_info = self._dispatcher.device_info
        self._attr_unique_id = f"{entry.entry_id}_return_to_clock"
        self._attr_has_entity_name = True
        self._attr_translation_key = "return_to_clock"
        self._attr_icon = "mdi:clock-outline"

    async def async_press(self):
        await self._dispatcher.return_to_clock()

class ActivateSceneButton(ButtonEntity):
    _attr_should_poll = False
    _attr_icon = "mdi:play-circle-outline"

    def __init__(self, entry):
        self._dispatcher = entry.runtime_data
        self._attr_device_info = self._dispatcher.device_info
        self._attr_unique_id = f"{entry.entry_id}_activate_scene"
        self._attr_has_entity_name = True
        self._attr_translation_key = "activate_scene"

    async def async_press(self):
        await self._dispatcher.activate_scene()
