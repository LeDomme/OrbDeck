"""Dispatcher contract tests with minimal HA doubles."""
import asyncio
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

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
        self.entry = entry
        def update_entry(target, *, options):
            target.options = options
        hass = types.SimpleNamespace(
            config_entries=types.SimpleNamespace(async_update_entry=Mock(side_effect=update_entry)),
            services=types.SimpleNamespace(has_service=lambda *a: True, async_call=AsyncMock()),
            states=types.SimpleNamespace(get=lambda entity: self.state),
        )
        self.dispatcher = self.mod.OrbDeckDispatcher(hass, entry)
        self.dispatcher._call = AsyncMock()

    async def test_background_errors_and_graph_values_not_logged(self):
        d = self.dispatcher
        with self.assertLogs(PACKAGE + ".dispatcher", level="DEBUG") as logs:
            d._report_error(RuntimeError("private widget response fixture"))
            with patch.object(self.mod, "async_graph_history", AsyncMock(return_value=[12345678, 12345679])):
                await d._refresh(sample_history=True)
        output = " ".join(logs.output)
        self.assertIn("RuntimeError", output)
        self.assertIn("2 graph samples", output)
        self.assertNotIn("private widget response fixture", output)
        self.assertNotIn("12345678", output)

    async def test_countdown_delivery_and_targeted_ticks(self):
        d = self.dispatcher
        d.hass.config = types.SimpleNamespace(time_zone="UTC")
        self.state.state = "paused"
        self.state.attributes = {"remaining": "0:01:30"}
        timer = {"kind": "countdown", "countdown_source": "timer", "entity_id": "timer.test"}
        duration = {"kind": "countdown", "countdown_source": "duration", "entity_id": "sensor.duration"}
        d.slots = {"1": timer, "2": duration}
        await d._countdown_tick(None)
        action, payload = d._call.await_args.args
        self.assertEqual((action, payload["slot"], payload["kind"], payload["value"], payload["unit"]),
                         ("set_widget_style", 1, "sensor", "00:01:30", "PAUSED"))
        await d._countdown_tick(None)
        self.assertEqual(d._call.await_count, 1)
        self.state.state = "idle"
        await d._countdown_tick(None)
        self.assertEqual(d._call.await_args.args[1]["value"], "IDLE")
        self.state.state = "unavailable"
        await d._countdown_tick(None)
        self.assertEqual(d._call.await_args.args[0], "set_empty_widget")
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual(d._scene_payload(batch, 20)["widget_kinds"][:2], ["empty:no_data"] * 2)
        d.slots = {"2": duration}
        self.assertEqual(d._countdown_slots(), set())

    async def test_countdown_tick_subscription_lifecycle(self):
        d = self.dispatcher
        d.slots = {"1": {"kind": "countdown", "countdown_source": "target", "countdown_target": "2027-01-01T00:00:00Z"}}
        callbacks = []
        def subscribe(*args):
            cancel = Mock()
            callbacks.append((args, cancel))
            return cancel
        with patch.object(self.mod, "async_track_time_interval", side_effect=subscribe):
            d.start()
            self.assertEqual(len(callbacks), 2)
            self.assertEqual(callbacks[1][0][2].total_seconds(), 1)
            d.slots = {"1": {"kind": "countdown", "countdown_source": "duration", "entity_id": "sensor.test"}}
            d._subscribe_scene()
            callbacks[1][1].assert_called_once()
            self.assertEqual(len(callbacks), 2)
            await d.stop()
            callbacks[0][1].assert_called_once()

    async def test_large_value_delivery(self):
        d = self.dispatcher
        d.slots = {"1": {"kind": "large", "entity_id": "sensor.test", "color": "teal"}}
        await d._refresh(slots={1})
        action, payload = d._call.await_args.args
        self.assertEqual((action, payload["kind"], payload["progress"]), ("set_large_widget", "large", -1))
        d.hass.services.has_service = lambda domain, service: not service.endswith("_set_large_widget")
        await d._refresh(slots={1})
        self.assertEqual(d._call.await_args.args[1]["kind"], "sensor")

    async def test_spanning_progress_delivery_and_fallback(self):
        d = self.dispatcher
        self.state.state = "72"
        config = {"kind": "span_progress", "entity_id": "sensor.test",
                  "minimum": 0, "maximum": 100, "color": "teal"}
        d.slots = {str(i): dict(config) for i in range(1, 6)}
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual([batch[i][1]["progress"] for i in range(1, 6)], [100, 100, 100, 60, 0])
        self.assertEqual(batch[3][1]["value"], "72%")
        self.assertTrue(all(action == "set_span_progress_widget" for action, _ in batch.values()))
        await d._apply_widget_scene(30)
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_widget_scene")
        self.assertEqual(payload["widget_kinds"], ["span_progress"] * 5)
        self.assertEqual(payload["widget_progress"], [100, 100, 100, 60, 0])
        d.hass.services.has_service = lambda domain, service: not service.endswith("_set_span_progress_widget")
        batch = {}
        await d._refresh(batch=batch)
        self.assertTrue(all(action == "set_widget_style" and p["kind"] == "progress"
                            and p["progress"] == 72 for action, p in batch.values()))

    async def test_mdi_delivery_atomic_legacy_and_delta(self):
        d = self.dispatcher
        cfg = {"kind": "sensor", "entity_id": "sensor.test", "color": "teal",
               "icon": "mdi:thermometer", "style_rules": [{"threshold": 5, "color": "red"}]}
        d.slots = {str(i): dict(cfg) for i in range(1, 6)}
        await d._refresh(slots={1}, force=False)
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_mdi_widget")
        self.assertEqual(payload["samples"], self.mod.mdi_bitmap("mdi:thermometer"))
        self.assertEqual(payload["color"], "red")
        self.assertEqual(len(payload["samples"]), 72)
        self.assertNotIn("kind", payload)
        await d._refresh(slots={1}, force=False)
        self.assertEqual(d._call.await_count, 1)
        await d._apply_widget_scene(30)
        action, full = d._call.await_args.args
        self.assertEqual(action, "set_widget_scene")
        self.assertEqual(full["widget_kinds"], ["mdi_icon"]*5)
        self.assertEqual(full["widget_counts"], [72]*5)
        self.assertEqual(full["widget_samples"], payload["samples"]*5)
        d.supports_mdi_widgets = lambda: False
        batch = {}
        await d._refresh(batch=batch)
        self.assertTrue(all(action == "set_widget_style" and p["kind"] == "sensor"
                            and "samples" not in p for action, p in batch.values()))
        d.supports_mdi_widgets = lambda: True
        d.slots["1"]["icon"] = "mdi:invalid-orbdeck"
        await d._refresh(slots={1})
        self.assertEqual(d._call.await_args.args[0], "set_widget_style")

    async def test_mdi_scene_notification_isolated_and_fallback(self):
        d = self.dispatcher
        d.scenes["mdi"] = {"name": "MDI", "slots": {"1": {
            "kind": "sensor", "entity_id": "sensor.test", "icon": "mdi:air-filter", "color": "blue"}}}
        original_slots = d.slots
        await d.show_notification(notification_id="mdi", content_type="scene", scene="mdi", duration=30)
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_notification_scene")
        self.assertEqual(payload["widget_kinds"][0], "mdi_icon")
        self.assertEqual(payload["widget_counts"][0], 72)
        self.assertEqual(payload["widget_samples"], self.mod.mdi_bitmap("mdi:air-filter"))
        self.assertIs(d.slots, original_slots)
        d.hass.services.has_service = lambda domain, service: not service.endswith("_set_mdi_widget")
        await d.show_notification(notification_id="mdi", content_type="scene", scene="mdi", duration=30)
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_notification_scene")
        self.assertEqual(payload["widget_kinds"][0], "sensor")
        self.assertEqual(payload["widget_counts"][0], 0)

    async def test_sensor_icon_delivery(self):
        d = self.dispatcher
        d.slots = {"1": {"kind": "sensor", "entity_id": "sensor.test", "color": "teal", "icon": "power"}}
        await d._refresh(slots={1})
        action, payload = d._call.await_args.args
        self.assertEqual((action, payload["kind"], payload["progress"]), ("set_icon_widget", "icon", 3))
        batch = {}
        await d._refresh(slots={1}, batch=batch)
        self.assertEqual(batch[1][1], payload)
        d.hass.services.has_service = lambda domain, service: not service.endswith("_set_icon_widget")
        await d._refresh(slots={1})
        action, payload = d._call.await_args.args
        self.assertEqual((action, payload["kind"], payload["progress"]), ("set_widget_style", "sensor", -1))

    async def test_calendar_delivery(self):
        d = self.dispatcher
        d.hass.config = types.SimpleNamespace(time_zone="Europe/Berlin")
        d.slots = {"1": {"kind": "calendar", "entity_id": "calendar.home", "color": "teal"}}
        self.state.state = "off"
        self.state.attributes = {"message": "Appointment", "start_time": "2026-12-12 15:30:00", "all_day": False}
        await d._refresh(slots={1})
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_calendar_widget")
        self.assertEqual((payload["kind"], payload["label"], payload["value"], payload["unit"]),
                         ("sensor", "APPOINTME…", "15:30", "12.12."))
        batch = {}
        await d._refresh(slots={1}, batch=batch)
        self.assertEqual(batch[1][1], payload)
        d.hass.services.has_service = lambda domain, service: not service.endswith("_set_calendar_widget")
        await d._refresh(slots={1})
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_widget_style")
        self.assertEqual(payload["label"], "APPOINT...")
        self.state.attributes = {}
        await d._refresh(slots={1})
        self.assertEqual(d._call.await_args.args[0], "set_empty_widget")

    async def test_date_without_entity(self):
        from datetime import date
        d = self.dispatcher
        d.hass.config = types.SimpleNamespace(time_zone="Europe/Berlin", language="de")
        d.slots = {"1": {"kind": "date", "date_language": "auto", "color": "teal"}}
        d.hass.states.get = Mock(side_effect=AssertionError("Date does not read an entity"))
        with patch.object(self.mod, "datetime") as clock:
            clock.now.return_value.date.return_value = date(2026, 12, 11)
            await d._refresh(slots={1})
            action, payload = d._call.await_args.args
            self.assertEqual(action, "set_widget_style")
            self.assertEqual((payload["kind"], payload["label"], payload["value"], payload["unit"], payload["progress"]),
                             ("sensor", "FREITAG", "11.12.", "2026", -1))
            batch = {}
            await d._refresh(slots={1}, batch=batch)
            self.assertEqual(batch[1][1], payload)
        d.hass.states.get.assert_not_called()

    async def test_current_weather_and_old_firmware_fallback(self):
        d = self.dispatcher
        d.slots = {"1": {"kind": "weather", "entity_id": "weather.home", "color": "teal", "decimals": 1}}
        self.state.state = "rainy"
        self.state.attributes = {"temperature": -2.5, "temperature_unit": "°C"}
        await d._refresh(slots={1})
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_weather_widget")
        self.assertEqual((payload["kind"], payload["progress"], payload["value"], payload["unit"], payload["label"]),
                         ("weather", 5, "-2.5", "°C", "RAIN"))
        batch = {}
        await d._refresh(slots={1}, batch=batch)
        self.assertEqual(batch[1][1]["progress"], 5)
        d.hass.services.has_service = lambda domain, service: not service.endswith("_set_weather_widget")
        await d._refresh(slots={1})
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_widget_style")
        self.assertEqual((payload["kind"], payload["progress"]), ("sensor", -1))

    async def test_daily_forecast_delivery(self):
        d = self.dispatcher
        d.slots = {"1": {"kind": "weather", "entity_id": "weather.home", "weather_period": "tomorrow", "color": "teal"}}
        self.state.state = "sunny"
        self.state.attributes = {"temperature": 30, "temperature_unit": "°C"}
        forecast = {"tomorrow": {"state": "rainy", "attributes": {"temperature": 12, "temperature_unit": "°C"}}}
        with patch.object(self.mod, "async_daily_forecast", AsyncMock(return_value=forecast)):
            await d._refresh(slots={1})
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_weather_widget")
        self.assertEqual((payload["label"], payload["value"], payload["progress"]), ("TOMORROW", "12.0", 5))
        with patch.object(self.mod, "async_daily_forecast", AsyncMock(return_value={})):
            await d._refresh(slots={1})
        self.assertEqual(d._call.await_args.args[0], "set_empty_widget")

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

    async def test_conditional_rotation_skips_waits_without_extra_writes_and_resumes(self):
        d = self.dispatcher
        gate = types.SimpleNamespace(state="off")
        power = types.SimpleNamespace(state="75")
        d.hass.states.get = lambda entity: {"binary_sensor.gate": gate, "sensor.power": power}.get(entity, self.state)
        d.rotation = [
            {"scene_id": "__clock__", "duration": 10,
             "condition": {"entity_id": "binary_sensor.gate", "operator": "eq", "value": "on"}},
            {"scene_id": d.scene_id, "duration": 20,
             "condition": {"entity_id": "sensor.power", "operator": "gt", "value": 50}},
        ]
        cancels = []
        def schedule(_hass, duration, callback):
            cancel = Mock()
            cancels.append((duration, callback, cancel))
            return cancel
        with patch.object(self.mod, "async_call_later", side_effect=schedule):
            await d.start_rotation()
            self.assertEqual(d.rotation_index, 1)
            self.assertTrue(d.rotation_enabled)
            self.assertFalse(d.rotation_waiting)
            self.assertEqual(cancels[-1][0], 20)
            d._call.assert_awaited_once()
            self.assertEqual(d._call.await_args.args[0], "set_widget_scene")
            power.state = "unavailable"
            # Changed state does not interrupt an already displayed step.
            self.assertEqual(d.rotation_index, 1)
            self.assertEqual(d._call.await_count, 1)
            await cancels[-1][1](None)
            self.assertTrue(d.rotation_active)
            self.assertTrue(d.rotation_waiting)
            self.assertIsNone(d.rotation_step)
            self.assertIsNone(d.rotation_index)
            self.assertFalse(d.rotation_pending)
            self.assertEqual(cancels[-1][0], 5)
            d._call.assert_awaited_with("clear_scene_override", {})
            calls = d._call.await_count
            for _ in range(3):
                await cancels[-1][1](None)
                self.assertEqual(cancels[-1][0], 5)
            self.assertEqual(d._call.await_count, calls)
            d.hass.config_entries.async_update_entry.assert_called_once()
            gate.state = "on"
            await cancels[-1][1](None)
            self.assertFalse(d.rotation_waiting)
            self.assertEqual(d.rotation_index, 0)
            self.assertEqual(cancels[-1][0], 10)
            # If only the clock condition matches, loop to the same eligible step.
            await cancels[-1][1](None)
            self.assertEqual(d.rotation_index, 0)
            self.assertEqual(cancels[-1][0], 10)
            d.hass.config_entries.async_update_entry.assert_called_once()
            gate.state = "off"
            await cancels[-1][1](None)
            self.assertTrue(d.rotation_waiting)
            _, callback, cancel = cancels[-1]
            await d.stop_rotation()
            self.assertFalse(d.rotation_enabled)
            self.assertFalse(d.rotation_waiting)
            cancel.assert_called_once()
            calls = d._call.await_count
            gate.state = "on"
            await callback(None)
            self.assertEqual(d._call.await_count, calls)

    async def test_all_false_start_restart_and_notification_isolation(self):
        d = self.dispatcher
        gate = types.SimpleNamespace(state="unknown")
        d.hass.states.get = lambda entity: gate if entity == "binary_sensor.gate" else self.state
        condition = {"entity_id": "binary_sensor.gate", "operator": "ne", "value": "off"}
        self.entry.options["rotation"] = [
            {"scene_id": d.scene_id, "duration": 10, "condition": condition},
            {"scene_id": "__clock__", "duration": 15, "condition": condition}]
        d.rotation = self.entry.options["rotation"]
        await d.show_notification(notification_id="test", content_type="text", message="WAIT", duration=0)
        token = d._notifications.items["test"]["token"]
        d._call.reset_mock()
        await d.start_rotation()
        self.assertTrue(d.rotation_waiting)
        d._call.assert_awaited_once_with("clear_scene_override", {})
        self.assertEqual(d._notifications.items["test"]["token"], token)
        gate.state = "on"
        await d._advance_rotation(d._rotation_generation)
        self.assertEqual(d.rotation_index, 0)
        self.assertEqual(d._notifications.items["test"]["token"], token)
        gate.state = "unavailable"
        await d._advance_rotation(d._rotation_generation)
        self.assertTrue(d.rotation_waiting)
        self.assertEqual(d._notifications.items["test"]["token"], token)
        self.assertFalse(any(c.args[0] == "clear_notification_scene" for c in d._call.await_args_list))
        await d.stop()
        self.assertTrue(self.entry.options["rotation_enabled"])
        d = self.restart_dispatcher()
        self.assertTrue(d.rotation_pending)
        await d._tick(None)
        self.assertTrue(d.rotation_waiting)
        self.assertFalse(d.rotation_pending)
        d._call.assert_awaited_once_with("clear_scene_override", {})
        gate.state = "on"
        await d._advance_rotation(d._rotation_generation)
        self.assertTrue(d.rotation_enabled)
        self.assertEqual(d.rotation_index, 0)
        # Disconnection keeps the preexisting rotation failure behavior.
        d.available = lambda: False
        await d._advance_rotation(d._rotation_generation)
        self.assertFalse(d.rotation_enabled)
        self.assertFalse(d.rotation_waiting)

    async def test_conditional_steps_do_not_affect_another_dispatcher(self):
        d = self.dispatcher
        gate = types.SimpleNamespace(state="off")
        d.hass.states.get = lambda entity: gate if entity == "binary_sensor.gate" else self.state
        condition = {"entity_id": "binary_sensor.gate", "operator": "eq", "value": "on"}
        d.rotation = [{"scene_id": d.scene_id, "duration": 5, "condition": condition},
                      {"scene_id": "__clock__", "duration": 10, "condition": condition}]
        entry = types.SimpleNamespace(data={"prefix": "other"}, options={"rotation": [
            {"scene_id": "__clock__", "duration": 30}, {"scene_id": "default", "duration": 30}]})
        other = self.mod.OrbDeckDispatcher(d.hass, entry)
        other._call = AsyncMock()
        await d.start_rotation()
        await other.start_rotation()
        self.assertTrue(d.rotation_waiting)
        self.assertEqual(other.rotation_index, 0)
        gate.state = "on"
        await d._advance_rotation(d._rotation_generation)
        self.assertEqual(d.rotation_index, 0)
        self.assertFalse(d.rotation_waiting)
        other._call.assert_awaited_once_with("clear_scene_override", {})
        self.assertEqual(other.rotation_index, 0)
        self.assertTrue(other.rotation_enabled)
        await d.stop_rotation()
        self.assertTrue(other.rotation_enabled)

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
        self.assertFalse(d.rotation_enabled)

    def restart_dispatcher(self):
        old = self.dispatcher
        d = self.mod.OrbDeckDispatcher(old.hass, self.entry)
        d._call = AsyncMock()
        self.dispatcher = d
        return d

    async def test_rotation_enable_survives_unload_and_restart(self):
        d = self.dispatcher
        steps = [{"scene_id": "__clock__", "duration": 10},
                 {"scene_id": d.scene_id, "duration": 20}]
        self.entry.options["rotation"] = steps
        d.rotation = steps
        await d.start_rotation()
        self.assertTrue(d.rotation_enabled)
        d.hass.config_entries.async_update_entry.assert_called_once()
        await d._advance_rotation(d._rotation_generation)
        await d.stop()
        self.assertTrue(self.entry.options["rotation_enabled"])
        d.hass.config_entries.async_update_entry.assert_called_once()
        d = self.restart_dispatcher()
        self.assertTrue(d.rotation_pending)
        self.assertFalse(d.rotation_active)
        d.available = lambda: False
        await d._tick(None)
        d._call.assert_not_awaited()
        self.assertTrue(d.rotation_pending)
        d.available = lambda: True
        await d._tick(None)
        self.assertTrue(d.rotation_active)
        self.assertFalse(d.rotation_pending)
        self.assertEqual(d.rotation_index, 0)
        d._call.assert_awaited_once_with("clear_scene_override", {})
        d.hass.config_entries.async_update_entry.assert_called_once()

    async def test_rotation_restore_requires_matching_catalog_epoch(self):
        old = self.dispatcher
        steps = [{"scene_id": "__clock__", "duration": 10},
                 {"scene_id": "default", "duration": 20}]
        self.entry.options.update(rotation_enabled=True)
        catalog = types.SimpleNamespace(scenes=old.scenes,
            rotation=lambda entry: steps, rotation_epoch=lambda entry: 1)
        d = self.mod.OrbDeckDispatcher(old.hass, self.entry, catalog=catalog)
        d._call = AsyncMock()
        self.assertFalse(d.rotation_pending)
        await d._tick(None)
        self.assertFalse(d.rotation_active)
        self.assertFalse(any(call.args[0] == "set_widget_scene" for call in d._call.await_args_list))
        await d.start_rotation()
        self.assertTrue(d.rotation_enabled)
        self.assertEqual(self.entry.options["rotation_epoch"], 1)
        await d.stop()
        d = self.mod.OrbDeckDispatcher(old.hass, self.entry, catalog=catalog)
        d._call = AsyncMock()
        self.assertTrue(d.rotation_pending)
        await d._tick(None)
        self.assertTrue(d.rotation_active)
        # Even if the effective steps are the same again, a new epoch
        # invalidates the previously saved intent.
        await d.async_replace_catalog(d.scenes, steps, 2)
        self.assertFalse(d.rotation_enabled)
        self.assertFalse(d.rotation_active)
        self.assertFalse(self.entry.options["rotation_enabled"])

    async def test_rotation_restore_retries_failed_start(self):
        self.entry.options.update(rotation_enabled=True, rotation=[
            {"scene_id": "__clock__", "duration": 10},
            {"scene_id": "default", "duration": 20},
        ])
        d = self.restart_dispatcher()
        d._call.side_effect = self.mod.HomeAssistantError("Not ready")
        await d._tick(None)
        self.assertTrue(d.rotation_pending)
        self.assertFalse(d.rotation_active)
        d._call.side_effect = None
        await d._tick(None)
        self.assertTrue(d.rotation_active)
        self.assertEqual(d.rotation_index, 0)
        d.hass.config_entries.async_update_entry.assert_not_called()

    async def test_rotation_off_cancels_pending_and_survives_restart(self):
        self.entry.options.update(rotation_enabled=True, rotation=[
            {"scene_id": "__clock__", "duration": 10},
            {"scene_id": "default", "duration": 20},
        ])
        d = self.restart_dispatcher()
        d.available = lambda: False
        await d.stop_rotation()
        self.assertFalse(d.rotation_enabled)
        self.assertFalse(d.rotation_pending)
        d._call.assert_not_awaited()
        await d.stop()
        d = self.restart_dispatcher()
        await d._tick(None)
        self.assertFalse(d.rotation_active)
        self.assertFalse(d.rotation_pending)
        self.assertFalse(any(call.args[0] == "set_widget_scene" for call in d._call.await_args_list))

    async def test_rotation_manual_scene_selection_persists_off(self):
        d = self.dispatcher
        d.rotation = [{"scene_id": "__clock__", "duration": 10},
                      {"scene_id": d.scene_id, "duration": 20}]
        await d.start_rotation()
        await d.select_scene(d.selected_scene)
        self.assertFalse(d.rotation_enabled)
        self.assertFalse(d.rotation_active)

    async def test_rotation_changed_playlist_persists_off(self):
        d = self.dispatcher
        d.rotation = [{"scene_id": "__clock__", "duration": 10},
                      {"scene_id": d.scene_id, "duration": 20}]
        await d.start_rotation()
        await d.async_replace_catalog(d.scenes, [])
        d._call.assert_awaited_with("clear_scene_override", {})
        self.assertFalse(d.rotation_enabled)
        self.assertFalse(d.rotation_active)

    async def test_edited_running_rotation_restarts_and_cancels_old_timer(self):
        d = self.dispatcher
        d.rotation = [{"scene_id": "__clock__", "duration": 10},
                      {"scene_id": d.scene_id, "duration": 20}]
        await d.start_rotation()
        old_generation = d._rotation_generation
        new = [{"scene_id": d.scene_id, "duration": 35},
               {"scene_id": "__clock__", "duration": 15}]
        d._call.reset_mock()
        await d.async_replace_catalog(d.scenes, new, 1)
        self.assertEqual(d.rotation, new)
        self.assertTrue(d.rotation_active)
        self.assertTrue(d.rotation_enabled)
        self.assertEqual(d.rotation_index, 0)
        self.assertEqual(self.entry.options["rotation_epoch"], 1)
        self.assertEqual(d._call.await_args.args[0], "set_widget_scene")
        count = d._call.await_count
        await d._advance_rotation(old_generation)
        self.assertEqual(d._call.await_count, count)
        await d.async_replace_catalog(d.scenes, new, 1)
        self.assertEqual(d._rotation_generation, old_generation+2)
        self.assertEqual(d._call.await_count, count)
        await d.stop_rotation()
        d._call.reset_mock()
        await d.async_replace_catalog(d.scenes, list(reversed(new)), 2)
        self.assertFalse(d.rotation_enabled)
        self.assertFalse(d.rotation_active)
        d._call.assert_not_awaited()

    async def test_edit_enabled_offline_and_failed_restart_remain_pending(self):
        d = self.dispatcher
        d.rotation = [{"scene_id": "__clock__", "duration": 10},
                      {"scene_id": d.scene_id, "duration": 20}]
        await d.start_rotation()
        new = [{"scene_id": "__clock__", "duration": 15},
               {"scene_id": d.scene_id, "duration": 25}]
        d.available = lambda: False
        d._call.reset_mock()
        await d.async_replace_catalog(d.scenes, new, 1)
        self.assertTrue(d.rotation_pending)
        self.assertEqual(self.entry.options["rotation_epoch"], 1)
        d._call.assert_not_awaited()
        d.available = lambda: True
        d._call.side_effect = self.mod.HomeAssistantError("Not ready")
        await d._tick(None)
        self.assertTrue(d.rotation_pending)
        d._call.side_effect = None
        await d._tick(None)
        self.assertTrue(d.rotation_active)
        self.assertFalse(d.rotation_pending)
        d._call.side_effect = self.mod.HomeAssistantError("Not ready")
        await d.async_replace_catalog(d.scenes, list(reversed(new)), 2)
        self.assertTrue(d.rotation_pending)
        self.assertTrue(d.rotation_enabled)
        self.assertEqual(self.entry.options["rotation_epoch"], 2)

    async def test_epoch_gap_never_rebinds_stale_runtime_enable(self):
        d = self.dispatcher
        d.rotation = [{"scene_id": "__clock__", "duration": 10},
                      {"scene_id": d.scene_id, "duration": 20}]
        await d.start_rotation()
        await d.async_replace_catalog(d.scenes, list(reversed(d.rotation)), 2)
        self.assertFalse(d.rotation_enabled)
        self.assertFalse(d.rotation_active)

    async def test_rotation_restore_rejects_insufficient_steps(self):
        self.entry.options.update(rotation_enabled=True, rotation=[
            {"scene_id": "__clock__", "duration": 10},
        ])
        d = self.restart_dispatcher()
        await d._tick(None)
        self.assertFalse(d.rotation_enabled)
        self.assertFalse(d.rotation_active)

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

    async def test_multi_orb_text_and_value_delivery(self):
        d = self.dispatcher
        cfg = {"kind": "span_text", "entity_id": "", "label": "OK", "color": "teal"}
        d.slots = {str(i): dict(cfg) for i in range(1, 6)}
        d._subscribe_scene()
        self.assertEqual(d._entity_slots, {})
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual([batch[i][1].get("value", " ") for i in range(1, 6)], list(" OK  "))
        self.assertEqual(batch[1][1]["mode"], "blank")
        self.assertEqual(batch[2][0], "set_large_widget")
        await d._apply_widget_scene(30)
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_widget_scene")
        self.assertEqual(payload["widget_kinds"], ["empty:blank", "large", "large", "empty:blank", "empty:blank"])
        cfg = {"kind": "span_value", "entity_id": "sensor.test", "color": "teal",
               "decimals": 0, "style_rules": [{"threshold": 100, "color": "red"}]}
        d.slots = {str(i): dict(cfg) for i in range(1, 6)}
        d._subscribe_scene()
        self.assertEqual(d._entity_slots, {"sensor.test": {1, 2, 3, 4, 5}})
        self.state.state = "12458"
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual([batch[i][1]["value"] for i in range(1, 6)], list("12458"))
        self.assertTrue(all(p["color"] == "red" for _, p in batch.values()))
        self.state.state = "unavailable"
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual(batch[3][1]["mode"], "no_data")
        self.assertTrue(all(batch[i][1]["mode"] == "blank" for i in (1, 2, 4, 5)))

    async def test_formatted_text_delivery_atomic_and_legacy(self):
        d = self.dispatcher
        d.slots = {"1": {"kind": "text", "label": "DRUCK FERTIG", "color": "teal",
                         "text_alignment": "left", "text_size": "small", "text_max_lines": "2"}}
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual((batch[1][0], batch[1][1]["progress"]), ("set_formatted_text_widget", 21))
        await d._apply_widget_scene(30)
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_widget_scene")
        self.assertEqual((payload["widget_kinds"][0], payload["widget_progress"][0]), ("text", 21))
        d.supports_formatted_text = lambda: False
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual((batch[1][0], batch[1][1]["progress"]), ("set_text_widget", -1))

    async def test_formatted_scene_notification_preserves_options(self):
        d = self.dispatcher
        d.scenes["formatted"] = {"name": "Formatted", "slots": {
            "1": {"kind": "text", "label": "HELLO", "text_alignment": "right",
                  "text_size": "medium", "text_max_lines": "1", "color": "teal"}}}
        original_slots = d.slots
        await d.show_notification(notification_id="test", content_type="scene", scene="formatted", duration=30)
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_notification_scene")
        self.assertEqual((payload["widget_kinds"][0], payload["widget_progress"][0]), ("text",28))
        self.assertIs(d.slots, original_slots)

    async def test_marquee_modes_speed_static_alignment_and_old_firmware(self):
        d = self.dispatcher
        cfg = {"kind": "span_text", "entity_id": "", "label": "OK", "color": "teal",
               "text_alignment": "right", "marquee_mode": "always", "marquee_speed": "fast"}
        d.slots = {str(i): dict(cfg) for i in range(1, 6)}
        batch = {}
        await d._refresh(batch=batch)
        self.assertTrue(all(action == "set_formatted_text_widget" and p["progress"] == 2
                            for action, p in batch.values()))
        await d._apply_widget_scene(30)
        self.assertEqual(d._call.await_args.args[1]["widget_progress"], [2]*5)
        d.supports_formatted_text = lambda: False
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual([batch[i][1].get("value", "") for i in range(1, 6)], ["", "", "", "O", "K"])
        cfg["label"] = "DRUCK FERTIG"
        d.slots = {str(i): dict(cfg) for i in range(1, 6)}
        batch = {}
        await d._refresh(batch=batch)
        self.assertTrue(all(action == "set_marquee_widget" and p["progress"] == -1
                            for action, p in batch.values()))
        cfg["marquee_mode"] = "off"
        d.slots = {str(i): dict(cfg) for i in range(1, 6)}
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual([batch[i][1]["value"] for i in range(1, 6)], list("DRUCK"))

    async def test_marquee_delivery_and_older_firmware(self):
        d = self.dispatcher
        cfg = {"kind": "span_text", "entity_id": "", "label": "DRUCK FERTIG", "color": "teal"}
        d.slots = {str(i): dict(cfg) for i in range(1, 6)}
        batch = {}
        await d._refresh(batch=batch)
        self.assertTrue(all(action == "set_marquee_widget" and p["value"] == "DRUCK FERTIG"
                            for action, p in batch.values()))
        await d._apply_widget_scene(30)
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_widget_scene")
        self.assertEqual(payload["widget_kinds"], ["marquee"] * 5)
        self.assertEqual(payload["widget_values"], ["DRUCK FERTIG"] * 5)
        d.supports_marquee = lambda: False
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual([batch[i][1]["value"] for i in range(1,6)], list("DRUCK"))

    async def test_multi_orb_graph_shared_history_atomic_and_fallback(self):
        d = self.dispatcher
        cfg = {"kind": "span_graph", "entity_id": "sensor.test", "color": "teal",
               "minimum": 0, "maximum": 100, "graph_auto_scale": False, "graph_minutes": 60}
        d.slots = {str(i): dict(cfg) for i in range(1, 6)}
        self.state.state = "72"
        query = AsyncMock(return_value=[0,100])
        d.hass.states.get = Mock(return_value=self.state)
        with patch.object(self.mod, "async_graph_history", query):
            batch = {}
            await d._refresh(batch=batch)
            self.assertEqual(query.await_count, 1)
            self.assertEqual(d.hass.states.get.call_count, 1)
            self.assertTrue(all(action == "set_span_graph_widget" for action, _ in batch.values()))
            self.assertEqual([batch[i][1]["samples"][0] for i in range(1,6)], [0,20,40,60,80])
            self.assertEqual([batch[i][1]["samples"][-1] for i in range(1,6)], [20,40,60,80,100])
            self.assertEqual(batch[3][1]["value"], "72.0")
            await d._apply_widget_scene(30)
            self.assertEqual(query.await_count, 1)
            action, payload = d._call.await_args.args
            self.assertEqual(action, "set_widget_scene")
            self.assertEqual(payload["widget_kinds"], ["span_graph"]*5)
            self.assertEqual(payload["widget_counts"], [7]*5)
            d.supports_span_graph = lambda: False
            batch = {}
            await d._refresh(batch=batch)
            self.assertEqual(batch[3][0], "set_graph_widget")
            self.assertEqual(batch[3][1]["samples"], [0,100])
            self.assertTrue(all(batch[i][1]["mode"] == "blank" for i in (1,2,4,5)))

    async def test_unified_notification_priority_and_rotation_isolation(self):
        d = self.dispatcher
        d.rotation = [{"scene_id": "__clock__", "duration": 30},
                      {"scene_id": d.scene_id, "duration": 30}]
        await d.start_rotation()
        original_id = d.scene_id
        original_slots = d.slots
        original_history = d._history
        generation = d._rotation_generation
        await d.show_notification(notification_id="printer", content_type="scene",
                                  scene=original_id, duration=0)
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_notification_scene")
        self.assertEqual(payload["timeout_s"], 30)
        self.assertEqual(payload["widget_kinds"][0], "progress")
        low_token = payload["notification_token"]
        await d.show_notification(notification_id="door", content_type="text",
                                  message="DRUCK FERTIG", priority="high", duration=60,
                                  color=[255,0,0])
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_notification_scene")
        self.assertEqual(payload["widget_kinds"], ["marquee"]*5)
        self.assertEqual(payload["widget_values"], ["DRUCK FERTIG"]*5)
        self.assertEqual(payload["widget_progress"], [-1]*5)
        self.assertEqual(payload["widget_colors"], ["#FF0000"]*5)
        self.assertNotEqual(payload["notification_token"], low_token)
        self.assertIs(d.slots, original_slots)
        self.assertIs(d._history, original_history)
        self.assertEqual(d.scene_id, original_id)
        self.assertTrue(d.rotation_active)
        await d._advance_rotation(generation)
        self.assertEqual(d._call.await_args.args[0], "set_widget_scene")
        await d.dismiss_notification("door")
        self.assertEqual(d._call.await_args.args[1]["notification_token"], low_token)
        await d.dismiss_notification()
        d._call.assert_awaited_with("clear_notification_scene", {})
        self.assertTrue(d.rotation_active)
        self.assertEqual(d._rotation_generation, generation)

    async def test_notification_update_and_expiry(self):
        d = self.dispatcher
        with patch.object(self.mod, "time", Mock(monotonic=Mock(return_value=100))):
            await d.show_notification(notification_id="a", content_type="text", message="OK", duration=10)
            token = d._call.await_args.args[1]["notification_token"]
            await d.show_notification(notification_id="a", content_type="text", message="NEW", duration=20)
            self.assertNotEqual(d._call.await_args.args[1]["notification_token"], token)
            self.assertEqual(len(d._notifications.items), 1)
        with patch.object(self.mod, "time", Mock(monotonic=Mock(return_value=121))):
            await d._expire_notifications(None)
        d._call.assert_awaited_with("clear_notification_scene", {})
        self.assertEqual(d._notifications.items, {})

    async def test_notification_missing_firmware(self):
        d = self.dispatcher
        d.supports_notifications = lambda: False
        with self.assertRaisesRegex(Exception, "Update OrbDeck firmware"):
            await d.show_notification(notification_id="a", content_type="text", message="OK")
        self.assertEqual(d._notifications.items, {})
        d._call.assert_not_awaited()

    async def test_single_orb_text_delivery_atomic_and_notification(self):
        d = self.dispatcher
        d.slots = {"1": {"kind": "text", "entity_id": "", "label": "Druck fertig", "color": "teal"},
                   "4": {"kind": "text", "entity_id": "sensor.status", "color": "#123456"}}
        self.state.state = "A"*40
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual(batch[1][0], "set_text_widget")
        self.assertEqual(batch[1][1]["value"], "DRUCK FERTIG")
        self.assertEqual(batch[4][1]["value"], "A"*31+"…")
        self.assertEqual(batch[4][1]["color"], "#123456")
        await d._apply_widget_scene(30)
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_widget_scene")
        self.assertEqual(payload["widget_kinds"][0], "text")
        self.assertEqual(payload["widget_counts"], [0]*5)
        d.scenes["text"] = {"name": "Text", "slots": d.slots}
        await d.show_notification(notification_id="test", content_type="scene", scene="text")
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_notification_scene")
        self.assertEqual(payload["widget_kinds"][3], "text")
        self.state.state = "unavailable"
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual(batch[4][1]["mode"], "no_data")
        d.supports_text = lambda: False
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual(batch[1][0], "set_large_widget")
        self.assertLessEqual(len(batch[1][1]["value"]), 8)

    async def test_analog_delivery_atomic_and_notification(self):
        d = self.dispatcher
        d.hass.config = types.SimpleNamespace(time_zone="Europe/Berlin")
        d.slots = {"1": {"kind": "analog", "clock_timezone": "UTC", "color": "teal"},
                   "4": {"kind": "analog", "clock_timezone": "Asia/Kathmandu",
                         "clock_seconds": False, "label": "NEPAL", "color": "green"}}
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual(batch[1][0], "set_analog_widget")
        self.assertEqual(batch[1][1]["value"], "0")
        self.assertEqual(batch[4][1]["value"], "20700")
        self.assertEqual(batch[4][1]["progress"], 0)
        await d._apply_widget_scene(30)
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_widget_scene")
        self.assertEqual(payload["widget_kinds"][3], "analog")
        self.assertEqual(payload["widget_counts"], [0]*5)
        d.scenes["clocks"] = {"name": "Clocks", "slots": d.slots}
        await d.show_notification(notification_id="clock", content_type="scene", scene="clocks")
        action, payload = d._call.await_args.args
        self.assertEqual(action, "set_notification_scene")
        self.assertEqual(payload["widget_values"][3], "20700")
        d.supports_analog = lambda: False
        batch = {}
        await d._refresh(batch=batch)
        self.assertEqual(batch[1][0], "set_empty_widget")
        self.assertEqual(batch[1][1]["empty_text"], "UPDATE")

    async def test_activate_selected_scene_without_changing_select(self):
        d = self.dispatcher
        selected = d.scene_id
        await d.return_to_clock()
        await d.activate_scene()
        self.assertEqual(d.scene_id, selected)
        d._call.assert_awaited_with("set_scene_override", {"face_name": "Widgets", "timeout_s": 0})
        d.rotation = [{"scene_id": "__clock__", "duration": 10},
                      {"scene_id": selected, "duration": 20}]
        await d.start_rotation()
        await d.activate_scene()
        self.assertFalse(d.rotation_active)
        self.assertFalse(d.rotation_enabled)
        d._call.assert_awaited_with("set_scene_override", {"face_name": "Widgets", "timeout_s": 0})
        d._call.reset_mock()
        d.available = lambda: False
        with self.assertRaisesRegex(Exception, "unavailable"):
            await d.activate_scene()
        d._call.assert_not_awaited()

    async def test_calendar_views_delivery_and_legacy_fallback(self):
        d = self.dispatcher
        d.hass.config = types.SimpleNamespace(time_zone="Europe/Berlin", language="de")
        d.slots = {"1": {"kind": "date", "date_view": "month", "color": "teal"},
                   "2": {"kind": "calendar", "calendar_view": "agenda", "entity_id": "calendar.home"},
                   "3": {"kind": "calendar", "calendar_view": "count", "entity_id": "calendar.home"}}
        agenda = {"kind": "agenda", "label": "TODAY", "value": "09:00MEETING   15:30ZAHNARZT  01",
                  "unit": "", "progress": -1}
        count = {"kind": "sensor", "label": "TODAY", "value": "3", "unit": "EVENTS", "progress": -1}
        async def view(*args, **kwargs):
            return agenda if args[2] == "agenda" else count
        self.state.attributes = {"start_time": "2026-12-17 15:30:00", "message": "Appointment"}
        with patch.object(self.mod, "async_calendar_view", side_effect=view):
            batch = {}
            await d._refresh(batch=batch)
            self.assertEqual(batch[1][1]["kind"], "month")
            self.assertEqual(batch[2][1]["kind"], "agenda")
            self.assertEqual(batch[3][1]["value"], "3")
            await d._apply_widget_scene(30)
            payload = d._call.await_args.args[1]
            self.assertEqual(payload["widget_kinds"][:3], ["month", "agenda", "sensor"])
            self.assertEqual(payload["widget_counts"], [0]*5)
            d.supports_calendar_layouts = lambda: False
            batch = {}
            await d._refresh(batch=batch)
            self.assertEqual(batch[1][1]["kind"], "sensor")
            self.assertEqual(batch[2][1]["kind"], "sensor")


    async def test_explicit_scene_id_activation_uses_existing_locked_path(self):
        d = self.dispatcher
        d.scenes["other"] = {"name": "Other", "slots": {}}
        await d.activate_scene_id("other")
        self.assertEqual(d.scene_id, "other")
        self.assertEqual(d._call.await_args.args, ("set_scene_override", {"face_name": "Widgets", "timeout_s": 0}))
        with self.assertRaisesRegex(Exception, "Unknown OrbDeck scene"):
            await d.activate_scene_id("missing")
        self.assertEqual(d.scene_id, "other")


if __name__ == "__main__":
    unittest.main()
