"""Register a companion device and link it to the native ESPHome device."""

import logging

from homeassistant.helpers import device_registry as dr

from .const import CONF_PREFIX, DOMAIN, REQUIRED_ACTIONS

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
    """Always register an owned device, even before ESPHome is connected.

    HA 2026.11 scopes device identities to config entries. An explicit via
    link represents the native connection without attempting to share ownership.
    """
    registry = dr.async_get(hass)
    prefix = entry.data[CONF_PREFIX]
    native_entries = hass.config_entries.async_entries("esphome")
    matches = [
        (native, mac) for native in native_entries
        if (mac := matching_mac(prefix, getattr(native, "runtime_data", None)))
    ]
    linked = None
    mac = None
    if len(matches) == 1:
        native, mac = matches[0]
        linked = registry.async_get_device_by_connection(
            (dr.CONNECTION_NETWORK_MAC, mac), native.entry_id
        )
    elif len(matches) > 1:
        _LOGGER.warning("Ambiguous ESPHome device for OrbDeck prefix %s", prefix)
    elif cached_mac := entry.data.get("device_mac"):
        # A previously verified match may still exist while ESPHome is offline.
        cached = [device for native in native_entries
                  if (device := registry.async_get_device_by_connection(
                      (dr.CONNECTION_NETWORK_MAC, cached_mac), native.entry_id
                  )) is not None]
        if len(cached) == 1:
            linked = cached[0]
            mac = cached_mac

    fields = {
        "identifiers": {(DOMAIN, prefix)},
        "name": entry.title,
        "manufacturer": "OrbDeck",
        "model": "Info Orbs companion",
    }
    if linked is not None:
        # Keep the MAC as an additional matching key for earlier beta devices,
        # but use an integration-owned identifier regardless of connectivity.
        fields["connections"] = {(dr.CONNECTION_NETWORK_MAC, mac)}
        fields["via_device_id"] = linked.id
        if entry.data.get("device_mac") != mac:
            hass.config_entries.async_update_entry(entry, data={**entry.data, "device_mac": mac})
    else:
        _LOGGER.debug("OrbDeck %s: native device link not yet available", prefix)
        # Reuse an existing beta 2 MAC-only device if native discovery is late.
        if (cached_mac := entry.data.get("device_mac")) and registry.async_get_device_by_connection(
            (dr.CONNECTION_NETWORK_MAC, cached_mac), entry.entry_id
        ) is not None:
            fields["connections"] = {(dr.CONNECTION_NETWORK_MAC, cached_mac)}
    return dr.DeviceInfo(**fields)
