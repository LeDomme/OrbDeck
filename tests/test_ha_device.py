"""Verify the exact ESPHome prefix and service contract for device matching."""
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch

PACKAGE = "orbdeck_device_test"


class DeviceTest(unittest.TestCase):
    def test_exact_matching(self):
        pkg = types.ModuleType(PACKAGE)
        pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/orbdeck")]
        dr = types.ModuleType("homeassistant.helpers.device_registry")
        dr.format_mac = lambda value: value.lower()
        dr.CONNECTION_NETWORK_MAC = "mac"
        dr.DeviceInfo = lambda **kwargs: kwargs
        registry = Mock()
        dr.async_get = lambda hass: registry
        helpers = types.ModuleType("homeassistant.helpers")
        helpers.device_registry = dr
        with patch.dict(sys.modules, {PACKAGE: pkg, "homeassistant": types.ModuleType("homeassistant"),
                                      "homeassistant.helpers": helpers,
                                      "homeassistant.helpers.device_registry": dr}):
            device = importlib.import_module(PACKAGE + ".device")
            runtime = types.SimpleNamespace(
                device_info=types.SimpleNamespace(name="orbdeck-test", mac_address="AA:BB:CC:DD:EE:FF"),
                services={i: types.SimpleNamespace(name=name) for i, name in enumerate(device.REQUIRED_ACTIONS)},
            )
            self.assertEqual(device.matching_mac("orbdeck_test", runtime), "aa:bb:cc:dd:ee:ff")
            self.assertIsNone(device.matching_mac("orbdeck_test2", runtime))
            runtime.services.clear()
            self.assertIsNone(device.matching_mac("orbdeck_test", runtime))
            self.assertIsNone(device.matching_mac("orbdeck_test", None))

            # The companion has its own device identity even without a native match.
            native = types.SimpleNamespace(entry_id="native", runtime_data=runtime)
            entry = types.SimpleNamespace(entry_id="companion", title="OrbDeck (orbdeck_test)",
                                          data={"prefix": "orbdeck_test"})
            manager = types.SimpleNamespace(async_entries=lambda domain: [native],
                                            async_update_entry=Mock())
            hass = types.SimpleNamespace(config_entries=manager)
            registry.async_get_device_by_connection.return_value = None
            info = device.resolve_device_info(hass, entry)
            self.assertEqual(info["identifiers"], {("orbdeck", "orbdeck_test")})
            self.assertNotIn("via_device_id", info)
            # When the exact service group is present, link to the native device
            # using its own config-entry scope, not the deprecated global lookup.
            runtime.services = {i: types.SimpleNamespace(name=name)
                                for i, name in enumerate(device.REQUIRED_ACTIONS)}
            registry.async_get_device_by_connection.return_value = types.SimpleNamespace(id="native-device")
            info = device.resolve_device_info(hass, entry)
            self.assertEqual(info["identifiers"], {("orbdeck", "orbdeck_test")})
            self.assertEqual(info["via_device_id"], "native-device")
            registry.async_get_device_by_connection.assert_called_with(
                ("mac", "aa:bb:cc:dd:ee:ff"), "native")
            manager.async_update_entry.assert_called_once()
