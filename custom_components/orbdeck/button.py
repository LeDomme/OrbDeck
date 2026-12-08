"""Explicit scene activation controls; startup never overrides the base clock."""

from homeassistant.components.button import ButtonEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([
        OrbDeckButton(entry, "show_widgets", "Show widgets (60 s)", 60),
        OrbDeckButton(entry, "show_widgets_hold", "Show widgets until cleared", 0),
        OrbDeckButton(entry, "return_to_clock", "Return to clock", None),
    ])


class OrbDeckButton(ButtonEntity):
    _attr_should_poll = False

    def __init__(self, entry, key, name, timeout):
        self._dispatcher = entry.runtime_data
        self._attr_device_info = self._dispatcher.device_info
        self._timeout = timeout
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = f"{entry.title} {name}"
        self._attr_icon = "mdi:clock-outline" if timeout is None else "mdi:view-dashboard"

    async def async_press(self):
        if self._timeout is None:
            await self._dispatcher.return_to_clock()
        else:
            await self._dispatcher.show(self._timeout)
