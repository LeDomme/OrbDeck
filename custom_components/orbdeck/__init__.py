"""OrbDeck companion: HA state delivery without a second ESPHome connection."""

from homeassistant.const import Platform

from .dispatcher import OrbDeckDispatcher
from .editor import async_setup_editor

PLATFORMS = [Platform.BUTTON, Platform.SELECT, Platform.SWITCH]


async def async_setup(hass, config):
    await async_setup_editor(hass)
    return True


async def async_setup_entry(hass, entry):
    dispatcher = OrbDeckDispatcher(hass, entry)
    entry.runtime_data = dispatcher
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    dispatcher.start()
    return True


async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.stop()
    return True
