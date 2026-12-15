"""Native HA sensors for the shared, device-independent API source library."""
from homeassistant.components.sensor import SensorEntity

from .source_registry import SOURCES_KEY


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    """Load one global sensor platform, not one copy per OrbDeck device."""
    if discovery_info is None:
        return
    hass.data[SOURCES_KEY].attach(async_add_entities)


class ApiSourceSensor(SensorEntity):
    _attr_should_poll = False
    _attr_icon = "mdi:api"
    _attr_available = False

    def __init__(self, manager, source, field):
        self.manager = manager
        self.field_id = field["id"]
        self._attr_unique_id = "api_" + self.field_id
        self.live = False
        self.configure(source, field)

    def configure(self, source, field):
        self._attr_name = f"OrbDeck {source['name']} {field['name']}"
        self._attr_native_unit_of_measurement = field["unit"] or None
        self.refresh()

    def refresh(self):
        value = self.manager.values.get(self.field_id)
        self._attr_native_value = value
        self._attr_available = value is not None
        if self.live:
            self.async_write_ha_state()

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.live = True
        self.refresh()
        if self.manager.entities.get(self.field_id) is not self:
            self.hass.async_create_task(self._remove_orphan())

    async def _remove_orphan(self):
        from homeassistant.helpers import entity_registry as er
        await self.async_remove(force_remove=True)
        registry = er.async_get(self.manager.hass)
        entity_id = registry.async_get_entity_id("sensor", "orbdeck", self.unique_id)
        if entity_id is not None:
            registry.async_remove(entity_id)

    async def async_will_remove_from_hass(self):
        self.live = False
        await super().async_will_remove_from_hass()
