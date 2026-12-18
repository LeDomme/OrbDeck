"""OrbDeck companion: HA state delivery without a second ESPHome connection."""

from homeassistant.const import Platform
from homeassistant.helpers.discovery import async_load_platform

from .dispatcher import OrbDeckDispatcher
from .editor import async_setup_editor
from .device import resolve_device_info
from .catalog import CATALOG_KEY, SceneCatalog, get_catalog
from .notification_services import async_setup_notification_services
from .source_registry import SOURCES_KEY, SourceRegistry
from .source_websocket import register_source_commands
from .bundle_websocket import register_bundle_commands
from .devices_websocket import register_device_commands

PLATFORMS = [Platform.BUTTON, Platform.SELECT, Platform.SWITCH]


async def async_setup(hass, config):
    catalog = SceneCatalog(hass)
    await catalog.initialize()
    hass.data[CATALOG_KEY] = catalog
    sources = SourceRegistry(hass, catalog)
    await sources.initialize()
    hass.data[SOURCES_KEY] = sources
    await async_setup_editor(hass)
    async_setup_notification_services(hass, catalog)
    register_source_commands(hass)
    register_bundle_commands(hass)
    register_device_commands(hass)
    await async_load_platform(hass, Platform.SENSOR, "orbdeck", {"api_sources": True}, config)
    return True


async def async_setup_entry(hass, entry):
    catalog = get_catalog(hass)
    await catalog.import_entries()
    dispatcher = OrbDeckDispatcher(hass, entry, catalog=catalog)
    dispatcher.device_info = resolve_device_info(hass, entry)
    entry.runtime_data = dispatcher
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    dispatcher.start()
    return True


async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.stop()
    return True
