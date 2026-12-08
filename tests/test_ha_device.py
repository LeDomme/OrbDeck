"""Verify the exact ESPHome prefix and service contract for device matching."""
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

PACKAGE = "orbdeck_device_test"


class DeviceTest(unittest.TestCase):
    def test_exact_matching(self):
        pkg = types.ModuleType(PACKAGE)
        pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/orbdeck")]
        dr = types.ModuleType("homeassistant.helpers.device_registry")
        dr.format_mac = lambda value: value.lower()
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
