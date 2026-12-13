"""Explicit scene activation controls; startup never overrides the base clock."""

from homeassistant.components.button import ButtonEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([
        OrbDeckButton(entry),
    ])


class OrbDeckButton(ButtonEntity):
    _attr_should_poll = False

    def __init__(self, entry):
        self._dispatcher = entry.runtime_data
        self._attr_device_info = self._dispatcher.device_info
        self._attr_unique_id = f"{entry.entry_id}_return_to_clock"
        self._attr_name = f"{entry.title} Return to clock"
        self._attr_icon = "mdi:clock-outline"

    async def async_press(self):
        await self._dispatcher.return_to_clock()
