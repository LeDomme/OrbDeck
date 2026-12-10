"""Dispatcher contract tests with minimal HA doubles."""
import asyncio
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/orbdeck"
PACKAGE = "orbdeck_dispatch_test"


class DispatcherTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        pkg = types.ModuleType(PACKAGE)
        pkg.__path__ = [str(ROOT)]
        ha = types.ModuleType("homeassistant")
        core = types.ModuleType("homeassistant.core")
        core.callback = lambda func: func
        exc = types.ModuleType("homeassistant.exceptions")
        exc.HomeAssistantError = type("HomeAssistantError", (Exception,), {})
        helpers = types.ModuleType("homeassistant.helpers")
        events = types.ModuleType("homeassistant.helpers.event")
        events.async_call_later = lambda *args: lambda: None
        events.async_track_state_change_event = lambda *args: lambda: None
        events.async_track_time_interval = lambda *args: lambda: None
        history = types.ModuleType(PACKAGE + ".history")
        history.async_graph_history = AsyncMock(return_value=[])
        self.modules = patch.dict(sys.modules, {
            PACKAGE: pkg, "homeassistant": ha, "homeassistant.core": core,
            "homeassistant.exceptions": exc, "homeassistant.helpers": helpers,
            "homeassistant.helpers.event": events, PACKAGE + ".history": history,
        })
        self.modules.start()
        self.addCleanup(self.modules.stop)
        self.mod = importlib.import_module(PACKAGE + ".dispatcher")
        self.addCleanup(sys.modules.pop, PACKAGE + ".dispatcher", None)
        config = {"kind": "progress", "entity_id": "input_number.test",
                  "color": "teal", "minimum": 0, "maximum": 100}
        entry = types.SimpleNamespace(data={"prefix": "test"}, options={
            "slots": {"1": config, "2": {**config, "kind": "graph"}},
        })
        self.state = types.SimpleNamespace(state="10", name="Test", attributes={})
        hass = types.SimpleNamespace(
            services=types.SimpleNamespace(has_service=lambda *a: True, async_call=AsyncMock()),
            states=types.SimpleNamespace(get=lambda entity: self.state),
        )
        self.dispatcher = self.mod.OrbDeckDispatcher(hass, entry)
        self.dispatcher._call = AsyncMock()

    async def test_event_batches_and_heartbeat(self):
        d = self.dispatcher
        event = types.SimpleNamespace(data={"entity_id": "input_number.test"})
        with patch.object(self.mod, "async_call_later", return_value=lambda: None) as timer:
            d._state_changed(event)
            d._state_changed(event)
            self.assertEqual(timer.call_count, 1)
            self.assertEqual(d._pending_slots, {1, 2})
            await d._flush_events(None)
            self.assertEqual(d._call.await_count, 2)
            self.mod.async_graph_history.assert_not_awaited()
            d._call.reset_mock()
            d._state_changed(event)
            await d._flush_events(None)
            d._call.assert_not_awaited()
            self.state.state = "20"
            d._state_changed(event)
            await d._flush_events(None)
            self.assertEqual(d._call.await_count, 2)
            await d._tick(None)
            self.mod.async_graph_history.assert_awaited_once()
            self.assertEqual(d._call.await_count, 7)

    async def test_changes_during_send_are_requeued(self):
        d = self.dispatcher
        event = types.SimpleNamespace(data={"entity_id": "input_number.test"})
        async def send(action, payload):
            if payload["slot"] == 1:
                d._state_changed(event)
        d._call.side_effect = send
        with patch.object(self.mod, "async_call_later", return_value=lambda: None) as timer:
            d._state_changed(event)
            await d._flush_events(None)
            self.assertEqual(d._pending_slots, {1, 2})
            self.assertEqual(timer.call_count, 2)
            await d.stop()
            self.assertFalse(d._pending_slots)
            d._state_changed(event)
            self.assertEqual(timer.call_count, 2)

    async def test_switch_scene_resets_old_data_and_subscriptions(self):
        d = self.dispatcher
        d.scenes["other"] = {"name": "Other", "slots": {
            "1": {"kind": "sensor", "entity_id": "sensor.other", "color": "teal"}
        }}
        d._history[1].append(20)
        d._recorder_cache[1] = (0, [10, 20])
        d._pending_slots.add(2)
        self.state.state = "unavailable"
        await d.select_scene("Other")
        self.assertEqual(d.selected_scene, "Other")
        self.assertEqual(d._entity_slots, {"sensor.other": {1}})
        self.assertFalse(d._history[1])
        self.assertFalse(d._recorder_cache)
        self.assertFalse(d._pending_slots)
        d._call.assert_any_await("clear_widget", {"slot": 1})
        d._call.assert_any_await("set_scene_override", {"face_name": "Widgets", "timeout_s": 0})

    async def test_restore_does_not_activate(self):
        d = self.dispatcher
        d.scenes["other"] = {"name": "Other", "slots": {}}
        await d.restore_scene("other")
        self.assertEqual(d.selected_scene, "Other")
        d._call.assert_not_awaited()

    async def test_rotation_and_manual_cancel(self):
        d = self.dispatcher
        d.rotation = [{"scene_id": "__clock__", "duration": 10},
                      {"scene_id": d.scene_id, "duration": 20}]
        with patch.object(self.mod, "async_call_later", return_value=lambda: None) as timer:
            await d.start_rotation()
            self.assertTrue(d.rotation_active)
            self.assertEqual(d.rotation_step, "Clock")
            d._call.assert_awaited_once_with("clear_scene_override", {})
            self.assertEqual(timer.call_args.args[1], 10)
            generation = d._rotation_generation
            await d._advance_rotation(generation)
            self.assertEqual(d.rotation_index, 1)
            action, payload = d._call.await_args.args
            self.assertEqual(action, "set_widget_scene")
            self.assertEqual(payload["timeout_s"], 25)
            self.assertEqual(payload["widget_kinds"], ["progress", "sensor", "clear", "clear", "clear"])
            self.assertEqual(timer.call_args.args[1], 20)
            await d._advance_rotation(generation)
            self.assertEqual(d.rotation_index, 0)
            await d.return_to_clock()
            self.assertFalse(d.rotation_active)
            calls = d._call.await_count
            await d._advance_rotation(generation)
            self.assertEqual(d._call.await_count, calls)

    async def test_rotation_atomic_payload_and_legacy_fallback(self):
        d = self.dispatcher
        d.rotation = [{"scene_id": d.scene_id, "duration": 5},
                      {"scene_id": "__clock__", "duration": 5}]
        self.mod.async_graph_history.return_value = [10, 20, 30]
        with patch.object(self.mod, "async_call_later", return_value=lambda: None) as timer:
            await d.start_rotation()
            d._call.assert_awaited_once()
            action, payload = d._call.await_args.args
            self.assertEqual(action, "set_widget_scene")
            self.assertEqual(payload["widget_kinds"], ["progress", "graph", "clear", "clear", "clear"])
            self.assertEqual(payload["widget_counts"], [0, 3, 0, 0, 0])
            self.assertEqual(payload["widget_samples"], [5, 50, 95])
            self.assertEqual(payload["timeout_s"], 10)
            self.assertEqual(timer.call_args.args[1], 5)
            await d.stop_rotation()
            d._call.reset_mock()
            d.supports_atomic_rotation = lambda: False
            await d.start_rotation()
            d._call.assert_any_await("set_scene_override", {"face_name": "Widgets", "timeout_s": 10})
            self.assertGreater(d._call.await_count, 1)
            await d.stop_rotation()

    async def test_rotation_disconnect_stops(self):
        d = self.dispatcher
        d.rotation = [{"scene_id": "__clock__", "duration": 10},
                      {"scene_id": d.scene_id, "duration": 20}]
        await d.start_rotation()
        d.available = lambda: False
        await d._advance_rotation(d._rotation_generation)
        self.assertFalse(d.rotation_active)
        self.assertIsNone(d.rotation_index)

    async def test_extended_and_legacy_widgets(self):
        d = self.dispatcher
        d.slots = {"1": {"kind": "disabled", "empty_mode": "blank"},
                   "2": {"kind": "sensor", "entity_id": "sensor.test", "color": "#FF0080"}}
        d._subscribe_scene()
        self.assertEqual(d._entity_slots, {"sensor.test": {2}})
        await d._refresh(slots={1, 2})
        d._call.assert_any_await("set_empty_widget", {"slot": 1, "mode": "blank", "empty_text": "", "ttl_s": 60})
        self.assertEqual(d._call.await_args.args[1]["color"], "#FF0080")
        d.supports_extended_widgets = lambda: False
        d._call.reset_mock()
        await d._refresh(slots={1, 2})
        d._call.assert_any_await("clear_widget", {"slot": 1})
        self.assertIn(d._call.await_args.args[1]["color"], ("teal","green","amber","red","blue","white"))

    async def test_unavailable_state_stops_refreshing(self):
        d = self.dispatcher
        await d._refresh(slots={1}, query_history=False, force=False)
        self.state.state = "unavailable"
        await d._refresh(slots={1}, query_history=False, force=False)
        self.assertNotIn(1, d._sent)
        self.state.state = "10"
        await d._refresh(slots={1}, query_history=False, force=False)
        self.assertEqual(d._call.await_count, 2)


if __name__ == "__main__":
    unittest.main()
