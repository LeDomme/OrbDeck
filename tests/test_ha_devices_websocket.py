"""Admin dashboard snapshot and targeted device actions without Home Assistant."""
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

PACKAGE = "orbdeck_devices_test"
pkg = types.ModuleType(PACKAGE)
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/orbdeck")]
sys.modules[PACKAGE] = pkg


class DevicesTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        def dispatcher(scene, rotation_active=False, pending=False):
            return types.SimpleNamespace(
                available=Mock(return_value=True), scene_id=scene,
                rotation_enabled=rotation_active or pending, rotation_active=rotation_active,
                rotation_pending=pending, rotation_waiting=False, rotation_index=0 if rotation_active else None,
                rotation_step="Office" if rotation_active else None,
                activate_scene_id=AsyncMock(), return_to_clock=AsyncMock(),
                start_rotation=AsyncMock(), stop_rotation=AsyncMock())
        self.one = types.SimpleNamespace(entry_id="one", title="First",
            data={"prefix": "orb_one", "device_mac": "aa"}, options={},
            runtime_data=dispatcher("office", True))
        self.two = types.SimpleNamespace(entry_id="two", title="Second",
            data={"prefix": "orb_two", "device_mac": "bb"}, options={},
            runtime_data=dispatcher("default", pending=True))
        self.entries = [self.one, self.two]
        self.loaded = list(self.entries)
        required = ("set_widget_style", "set_graph_widget", "clear_widget",
                    "set_scene_override", "clear_scene_override")
        def native(key, mac, connected):
            return types.SimpleNamespace(entry_id="native_"+key, runtime_data=types.SimpleNamespace(
                device_info=types.SimpleNamespace(name="orb-"+key, mac_address=mac),
                available=connected, services={name: types.SimpleNamespace(name=name) for name in required}))
        self.native = [native("one", "aa", True), native("two", "bb", False)]
        def device(key, name):
            return types.SimpleNamespace(id=key, name=name, name_by_user=None)
        self.companions = {"one": device("companion_one", "First"), "two": device("companion_two", "Second")}
        self.companions["one"].name_by_user = "Office Orb"
        self.natives = {("aa", "native_one"): device("hardware_one", "ESPHome 1"),
                        ("bb", "native_two"): device("hardware_two", "ESPHome 2")}
        registry = types.SimpleNamespace(
            async_get_device_by_identifier=lambda identifier, entry_id: self.companions.get(entry_id),
            async_get_device_by_connection=lambda connection, entry_id: self.natives.get((connection[1], entry_id)))
        dr = types.SimpleNamespace(async_get=lambda _: registry, format_mac=lambda x: x,
                                   CONNECTION_NETWORK_MAC="mac")
        def entity(name, key, platform="esphome"):
            return types.SimpleNamespace(platform=platform, original_name=name, entity_id=key)
        self.entities = {"hardware_one": [
            entity("Effective Scene", "sensor.renamed"),
            entity("Scene Layer", "sensor.layer"),
            entity("Effective Scene", "sensor.wrong", "other")],
            "hardware_two": [entity("Effective Scene", "sensor.offline")]}
        er = types.SimpleNamespace(async_get=lambda _: None,
                                   async_entries_for_device=lambda _, key: self.entities.get(key, []))
        self.states = {"sensor.renamed": types.SimpleNamespace(state="Widgets"),
                       "sensor.layer": types.SimpleNamespace(state="Override"),
                       "sensor.offline": types.SimpleNamespace(state="Nixie")}
        self.catalog = types.SimpleNamespace(
            rotation_revision="r1", scenes={"office": {"name": "Office"}, "default": {"name": "Default"}},
            rotations={"loop": {"name": "Loop", "steps": [1, 2]}},
            assigned_rotation=lambda key: "loop" if key=="one" else None,
            rotation=lambda entry: [1,2] if entry.entry_id=="one" else [],
            rotation_epoch=lambda _: 0, assign_rotation=AsyncMock())
        self.hass = types.SimpleNamespace(
            config_entries=types.SimpleNamespace(
                async_entries=lambda domain: self.entries if domain=="orbdeck" else self.native,
                async_loaded_entries=lambda _: self.loaded),
            states=types.SimpleNamespace(get=self.states.get))
        api = types.SimpleNamespace(websocket_command=lambda _: lambda f: f,
            require_admin=lambda f: f, async_response=lambda f: f)
        vol = types.SimpleNamespace(Required=lambda x: x, Optional=lambda x: x,
            All=lambda *a: a, Any=lambda *a: a, Length=lambda **kw: kw, In=lambda x: x)
        modules = {
            "homeassistant": types.ModuleType("homeassistant"),
            "homeassistant.components": types.SimpleNamespace(websocket_api=api),
            "homeassistant.core": types.SimpleNamespace(callback=lambda f: f),
            "homeassistant.exceptions": types.SimpleNamespace(HomeAssistantError=type("HomeAssistantError", (Exception,), {})),
            "homeassistant.helpers": types.SimpleNamespace(device_registry=dr, entity_registry=er),
            "probatio": vol, PACKAGE+".catalog": types.SimpleNamespace(get_catalog=lambda _: self.catalog),
        }
        ctx=patch.dict(sys.modules, modules);ctx.start()
        self.addCleanup(ctx.stop)
        self.mod=importlib.import_module(PACKAGE+".devices_websocket")
        self.addCleanup(sys.modules.pop, PACKAGE+".devices_websocket", None)
        self.addCleanup(sys.modules.pop, PACKAGE+".device", None)

    def test_snapshot_preserves_device_identity_and_actual_presentation(self):
        first, second = self.mod.device_snapshot(self.hass)["devices"]
        self.assertEqual((first["id"], first["title"], first["companion_device_id"], first["native_device_id"]),
                         ("one", "Office Orb", "companion_one", "hardware_one"))
        self.assertEqual((first["status"], first["presentation"], first["presentation_layer"]),
                         ("online", "Widgets", "Override"))
        self.assertTrue(first["can_display"])
        self.assertTrue(first["rotation_active"])
        self.assertEqual((first["rotation_step"], first["step_number"], first["total_steps"]), ("Office", 1, 2))
        self.assertEqual(second["status"], "offline")
        self.assertIsNone(second["presentation"])  # do not show stale online state
        self.assertFalse(second["can_display"])
        self.assertTrue(second["rotation_pending"])

    def test_waiting_for_conditions_is_not_pending_restore_or_active_step(self):
        dispatcher = self.one.runtime_data
        dispatcher.rotation_index = None
        dispatcher.rotation_step = None
        dispatcher.rotation_waiting = True
        first, second = self.mod.device_snapshot(self.hass)["devices"]
        self.assertTrue(first["rotation_active"])
        self.assertTrue(first["rotation_enabled"])
        self.assertTrue(first["rotation_waiting"])
        self.assertFalse(first["rotation_pending"])
        self.assertIsNone(first["step_number"])
        self.assertFalse(second["rotation_waiting"])
        self.assertTrue(second["rotation_pending"])

    def test_unknown_and_unloaded_are_distinct(self):
        self.native.clear()
        self.loaded.remove(self.two)
        self.two.options={"rotation_enabled": True}
        first, second=self.mod.device_snapshot(self.hass)["devices"]
        self.assertEqual(first["status"],"unknown")
        self.assertTrue(first["can_display"])
        self.assertIsNone(first["native_device_id"])
        self.assertEqual(second["status"],"not_loaded")
        self.assertTrue(second["rotation_pending"])
        self.assertFalse(second["can_display"])

    async def test_ambiguous_link_never_guesses(self):
        self.native.append(types.SimpleNamespace(entry_id="duplicate",runtime_data=self.native[0].runtime_data))
        first=self.mod.device_snapshot(self.hass)["devices"][0]
        self.assertEqual(first["status"],"ambiguous")
        self.assertIsNone(first["native_device_id"])
        self.assertIsNone(first["presentation"])
        self.assertFalse(first["can_display"])
        self.assertFalse(first["can_assign"])
        with self.assertRaisesRegex(ValueError,"Multiple ESPHome"):
            await self.mod.device_action(self.hass,{"entry_id":"one","action":"stop_rotation"})
        self.one.runtime_data.stop_rotation.assert_not_awaited()

    async def test_control_one_device_never_broadcasts(self):
        await self.mod.device_action(self.hass, {"entry_id":"one","action":"activate_scene","scene_id":"office"})
        self.one.runtime_data.activate_scene_id.assert_awaited_once_with("office")
        await self.mod.device_action(self.hass, {"entry_id":"one","action":"return_to_clock"})
        self.one.runtime_data.return_to_clock.assert_awaited_once()
        await self.mod.device_action(self.hass, {"entry_id":"one","action":"start_rotation"})
        self.one.runtime_data.start_rotation.assert_awaited_once()
        self.two.runtime_data.activate_scene_id.assert_not_awaited()
        self.two.runtime_data.return_to_clock.assert_not_awaited()
        self.two.runtime_data.start_rotation.assert_not_awaited()

    async def test_offline_stop_and_assign_but_no_display_actions(self):
        for action in ("activate_scene","return_to_clock","start_rotation"):
            with self.assertRaisesRegex(ValueError,"unavailable"):
                await self.mod.device_action(self.hass,{"entry_id":"two","action":action,"scene_id":"default"})
        await self.mod.device_action(self.hass,{"entry_id":"two","action":"stop_rotation"})
        self.two.runtime_data.stop_rotation.assert_awaited_once()
        self.one.runtime_data.stop_rotation.assert_not_awaited()
        await self.mod.device_action(self.hass,{"entry_id":"two","action":"assign_rotation","rotation_id":"loop","revision":"r1"})
        self.catalog.assign_rotation.assert_awaited_once_with("two","loop","r1")

    async def test_removed_device_and_stale_assignment(self):
        self.entries.remove(self.one)
        with self.assertRaisesRegex(ValueError,"no longer exists"):
            await self.mod.device_action(self.hass,{"entry_id":"one","action":"stop_rotation"})
        self.one.runtime_data.stop_rotation.assert_not_awaited()
        self.catalog.assign_rotation.side_effect=ValueError("Configuration changed.")
        connection=types.SimpleNamespace(send_result=Mock(),send_error=Mock())
        await self.mod._action(self.hass,connection,{"id":1,"entry_id":"two","action":"assign_rotation","rotation_id":None,"revision":"stale"})
        connection.send_error.assert_called_once_with(1,"device_error","Configuration changed.")
        connection.send_result.assert_not_called()

    async def test_assignment_requires_explicit_revision_and_target(self):
        for msg in ({"rotation_id":"loop"}, {"revision":"r1"}):
            with self.assertRaisesRegex(ValueError, "Choose a rotation"):
                await self.mod.device_action(self.hass,{"entry_id":"two","action":"assign_rotation",**msg})
        self.catalog.assign_rotation.assert_not_awaited()

    async def test_duplicate_companion_prefix_is_not_addressable(self):
        self.two.data["prefix"]="orb_one"
        self.assertTrue(all(d["status"]=="ambiguous" for d in self.mod.device_snapshot(self.hass)["devices"]))
        with self.assertRaisesRegex(ValueError,"conflicting device links"):
            await self.mod.device_action(self.hass,{"entry_id":"one","action":"activate_scene","scene_id":"office"})
        self.one.runtime_data.activate_scene_id.assert_not_awaited()
