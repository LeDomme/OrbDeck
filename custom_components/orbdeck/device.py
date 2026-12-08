"""Associate companion entities with the existing physical ESPHome device."""

import logging

from homeassistant.helpers import device_registry as dr

from .const import CONF_PREFIX, REQUIRED_ACTIONS

_LOGGER = logging.getLogger(__name__)


def matching_mac(prefix, runtime):
    """Match the exact ESPHome action naming contract, not display names."""
    info = getattr(runtime, "device_info", None)
    if info is None or info.name.replace("-", "_") != prefix:
        return None
    services = getattr(runtime, "services", {})
    if not set(REQUIRED_ACTIONS).issubset({service.name for service in services.values()}):
        return None
    return dr.format_mac(info.mac_address)


def resolve_device_info(hass, entry):
    """Reuse the ESPHome MAC identity; never invent a second hardware device."""
    registry = dr.async_get(hass)
    prefix = entry.data[CONF_PREFIX]
    matches = {
        mac for native in hass.config_entries.async_entries("esphome")
        if (mac := matching_mac(prefix, getattr(native, "runtime_data", None)))
    }
    if len(matches) > 1:
        _LOGGER.warning("Ambiguous ESPHome device for OrbDeck prefix %s", prefix)
        return None
    mac = next(iter(matches), entry.data.get("device_mac"))
    if not mac:
        _LOGGER.warning("OrbDeck %s: no verified ESPHome device yet; reload after it connects", prefix)
        return None
    connections = {(dr.CONNECTION_NETWORK_MAC, mac)}
    existing = registry.async_get_device(connections=connections)
    if existing is None or not any(
        native.entry_id in existing.config_entries
        for native in hass.config_entries.async_entries("esphome")
    ):
        _LOGGER.warning("OrbDeck %s: ESPHome device is not in the registry yet; reload after it connects", prefix)
        return None
    if entry.data.get("device_mac") != mac:
        hass.config_entries.async_update_entry(entry, data={**entry.data, "device_mac": mac})
    # Only the verified connection is provided; ESPHome owns the device metadata.
    return dr.DeviceInfo(connections=connections)
