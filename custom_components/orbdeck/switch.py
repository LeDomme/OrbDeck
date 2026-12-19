"""Persistent enable switch for the configured scene playlist."""

from homeassistant.components.switch import SwitchEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([OrbDeckRotationSwitch(entry)])


class OrbDeckRotationSwitch(SwitchEntity):
    _attr_should_poll = False
    _attr_icon = "mdi:autorenew"

    def __init__(self, entry):
        self._dispatcher = entry.runtime_data
        self._attr_device_info = self._dispatcher.device_info
        self._attr_unique_id = f"{entry.entry_id}_scene_rotation"
        self._attr_has_entity_name = True
        self._attr_translation_key = "scene_rotation"

    @property
    def is_on(self):
        return self._dispatcher.rotation_enabled or self._dispatcher.rotation_active

    @property
    def extra_state_attributes(self):
        return {
            "current_step": self._dispatcher.rotation_step,
            "step_number": (self._dispatcher.rotation_index + 1
                            if self._dispatcher.rotation_index is not None else None),
            "total_steps": len(self._dispatcher.rotation),
            "rotation_pending": self._dispatcher.rotation_pending,
            "rotation_waiting": self._dispatcher.rotation_waiting,
        }

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(self._dispatcher.add_state_listener(self.async_write_ha_state))

    async def async_turn_on(self, **kwargs):
        await self._dispatcher.start_rotation()

    async def async_turn_off(self, **kwargs):
        await self._dispatcher.stop_rotation()
