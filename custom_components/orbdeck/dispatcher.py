"""Deliver configured HA state through existing ESPHome services."""

import asyncio
from collections import deque
from copy import copy
from math import ceil
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from types import SimpleNamespace
import logging
import time

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import (
    async_call_later, async_track_state_change_event, async_track_time_interval,
)

from .mdi_icons import mdi_bitmap
from .const import (CONF_PREFIX, CONF_ROTATION_ENABLED, CONF_ROTATION_EPOCH, POLL_SECONDS, REQUIRED_ACTIONS,
                    TTL_SECONDS, DEFAULT_GRAPH_MINUTES, EVENT_BATCH_SECONDS, WIDGET_ICONS)
from .formatting import finite_number, normalize_history, percent, pixel_text, pixel_value, multi_orb_chars, split_span_graph, single_orb_text
from .text_format import text_layout_progress, marquee_progress
from .history import async_graph_history
from .weather import async_daily_forecast, FORECAST_LABELS
from .date_widget import date_fields, month_fields
from .analog_widget import clock_payload
from .countdown_widget import countdown_fields
from .calendar_widget import calendar_fields, async_calendar_view
from .styles import resolve_style
from .colors import legacy_color
from .scenes import load_scenes
from .rotation import CLOCK_STEP, CONDITION_RETRY_SECONDS, load_rotation, next_matching_step
from .notifications import NotificationQueue, LEASE_SECONDS

_LOGGER = logging.getLogger(__name__)
ROTATION_HANDOFF_SECONDS = 5
WEATHER_CONDITIONS = {
    "sunny": (1, "SUNNY"),
    "clear-night": (2, "CLEAR"),
    "partlycloudy": (3, "PART CLOUD"),
    "cloudy": (4, "CLOUDY"),
    "rainy": (5, "RAIN"),
    "pouring": (6, "POURING"),
    "snowy": (7, "SNOW"),
    "snowy-rainy": (8, "SLEET"),
    "lightning": (9, "LIGHTNING"),
    "lightning-rainy": (10, "STORM"),
    "hail": (11, "HAIL"),
    "fog": (12, "FOG"),
    "windy": (13, "WINDY"),
    "windy-variant": (14, "WINDY"),
    "exceptional": (0, "WEATHER"),
}


class OrbDeckDispatcher:
    """Coalesce state changes and serialize all device writes."""

    def __init__(self, hass, entry, catalog=None):
        self.hass = hass
        self._entry = entry
        self.prefix = entry.data[CONF_PREFIX]
        self.scenes = catalog.scenes if catalog else load_scenes(entry.options)
        self.rotation = catalog.rotation(entry) if catalog else load_rotation(entry.options, self.scenes)
        self._rotation_epoch = catalog.rotation_epoch(entry) if catalog else 0
        self.rotation_active = False
        self.rotation_index = None
        self.rotation_waiting = False
        self._rotation_next_index = 0
        self._rotation_generation = 0
        self._cancel_rotation = None
        self._state_listeners = set()
        self.scene_id = next(iter(self.scenes))
        self.slots = dict(self.scenes[self.scene_id]["slots"])
        self._lock = asyncio.Lock()
        self._stopped = False
        self._unsubscribe = None
        self._unsubscribe_states = None
        self._unsubscribe_countdown = None
        self._cancel_batch = None
        self._flushing_events = False
        self._pending_slots = set()
        self._sent = {}
        self._entity_slots = {}
        for slot, config in self.slots.items():
            if config.get("kind") != "disabled" and config.get("entity_id"):
                self._entity_slots.setdefault(config["entity_id"], set()).add(int(slot))
        self._cleared = set()
        # A reload may replace the previous layout, even with the same scene ID.
        self._reset_slots = set(range(1, 6))
        self._history = {i: deque(maxlen=32) for i in range(1, 6)}
        self._had_error = False
        self._recorder_cache = {}
        self._graph_sources = {}
        self._notifications = NotificationQueue()
        self._notification_sent = False
        self._notification_render = None
        self._notification_render_token = None
        self._cancel_notification = None

    def available(self):
        return all(self.hass.services.has_service("esphome", f"{self.prefix}_{a}")
                   for a in REQUIRED_ACTIONS)

    def supports_notifications(self):
        return all(self.hass.services.has_service("esphome", f"{self.prefix}_{action}")
                   for action in ("set_notification_scene", "clear_notification_scene"))

    def supports_extended_widgets(self):
        return self.hass.services.has_service("esphome", f"{self.prefix}_set_empty_widget")

    def supports_weather(self):
        return self.hass.services.has_service("esphome", f"{self.prefix}_set_weather_widget")

    def supports_calendar_layouts(self):
        return self.hass.services.has_service("esphome", f"{self.prefix}_set_calendar_layout")

    def supports_calendar_ellipsis(self):
        return self.hass.services.has_service("esphome", f"{self.prefix}_set_calendar_widget")

    def supports_mdi_widgets(self):
        return self.hass.services.has_service("esphome", f"{self.prefix}_set_mdi_widget")

    def supports_icon_widgets(self):
        return self.hass.services.has_service("esphome", f"{self.prefix}_set_icon_widget")

    def supports_analog(self):
        return self.hass.services.has_service("esphome", f"{self.prefix}_set_analog_widget")

    def supports_text(self):
        return self.hass.services.has_service("esphome", f"{self.prefix}_set_text_widget")

    def supports_formatted_text(self):
        return self.hass.services.has_service("esphome", f"{self.prefix}_set_formatted_text_widget")

    def supports_marquee(self):
        return self.hass.services.has_service("esphome", f"{self.prefix}_set_marquee_widget")

    def supports_span_graph(self):
        return self.hass.services.has_service("esphome", f"{self.prefix}_set_span_graph_widget")

    def supports_span_progress(self):
        return self.hass.services.has_service("esphome", f"{self.prefix}_set_span_progress_widget")

    def supports_large_widgets(self):
        return self.hass.services.has_service("esphome", f"{self.prefix}_set_large_widget")

    def supports_atomic_rotation(self):
        return self.hass.services.has_service("esphome", f"{self.prefix}_set_widget_scene")

    async def _call(self, action, data):
        await self.hass.services.async_call(
            "esphome", f"{self.prefix}_{action}", data, blocking=True
        )

    async def _send_widget(self, action, payload, force):
        """Suppress unchanged event payloads; periodic sends always renew TTL."""
        slot = payload["slot"]
        signature = (action, payload)
        if not force and self._sent.get(slot) == signature:
            return
        await self._call(action, payload)
        self._sent[slot] = signature
        self._reset_slots.discard(slot)

    @callback
    def start(self):
        self._unsubscribe = async_track_time_interval(
            self.hass, self._tick, timedelta(seconds=POLL_SECONDS)
        )
        self._subscribe_scene()
        self._pending_slots.update(range(1, 6))
        self._schedule_batch()

    @callback
    def _subscribe_scene(self):
        if self._unsubscribe_states is not None:
            self._unsubscribe_states()
            self._unsubscribe_states = None
        self._entity_slots = {}
        for slot, config in self.slots.items():
            if config.get("kind") != "disabled" and config.get("entity_id"):
                self._entity_slots.setdefault(config["entity_id"], set()).add(int(slot))
        if self._entity_slots and self._unsubscribe is not None:
            self._unsubscribe_states = async_track_state_change_event(
                self.hass, list(self._entity_slots), self._state_changed
            )

        if self._unsubscribe_countdown is not None:
            self._unsubscribe_countdown()
            self._unsubscribe_countdown = None
        if self._unsubscribe is not None and self._countdown_slots():
            self._unsubscribe_countdown = async_track_time_interval(
                self.hass, self._countdown_tick, timedelta(seconds=1)
            )

    def _countdown_slots(self):
        return {int(i) for i, cfg in self.slots.items()
                if cfg.get("kind") == "countdown" and cfg.get("countdown_source") != "duration"}

    async def _countdown_tick(self, now):
        """Refresh only time-derived values; normal heartbeat renews all leases."""
        if self._stopped or self._lock.locked() or self._had_error:
            return
        try:
            async with self._lock:
                if self._stopped or self.rotation_pending or self.rotation_waiting or (
                    self.rotation_active and self.rotation_index is not None
                    and self.rotation[self.rotation_index]["scene_id"] == CLOCK_STEP
                ) or not self.available():
                    return
                await self._refresh(slots=self._countdown_slots(), query_history=False, force=False)
        except HomeAssistantError as err:
            self._report_error(err)

    @callback
    def _bind_scene(self, scene_id, force=False):
        if scene_id == self.scene_id and not force:
            return
        self.scene_id = scene_id
        self.slots = dict(self.scenes[scene_id]["slots"])
        self._pending_slots.clear()
        self._cleared.clear()
        self._sent.clear()
        self._reset_slots = set(range(1, 6))
        for history in self._history.values():
            history.clear()
        self._recorder_cache.clear()
        self._graph_sources.clear()
        self._subscribe_scene()

    async def async_replace_catalog(self, scenes, rotation, rotation_epoch=0):
        """Refresh shared definitions without recreating HA entities."""
        async with self._lock:
            if self._stopped:
                return
            selected = self.scene_id if self.scene_id in scenes else next(iter(scenes))
            changed = selected != self.scene_id or self.scenes.get(selected) != scenes[selected]
            restart = False
            if rotation != self.rotation or rotation_epoch != self._rotation_epoch:
                was_running = self.rotation_active
                restart = (rotation != self.rotation and rotation_epoch == self._rotation_epoch + 1
                           and self.rotation_enabled
                           and len(self.rotation) >= 2 and len(rotation) >= 2)
                self._stop_rotation(preserve_enabled=restart)
                self.rotation = rotation
                self._rotation_epoch = rotation_epoch
                if restart:
                    self._set_rotation_enabled(True)
                elif was_running and self.available():
                    try:
                        await self._call("clear_scene_override", {})
                    except HomeAssistantError as err:
                        # The previous finite firmware override still expires.
                        self._report_error(err)
            self.scenes = scenes
            if changed:
                self._bind_scene(selected, force=True)
                self._pending_slots.update(range(1, 6))
                if self._unsubscribe is not None:
                    self._schedule_batch()
            if restart and self.available():
                try:
                    await self._start_rotation_locked(restoring=True)
                except Exception as err:
                    # Keep valid enable intent pending for the normal heartbeat.
                    self._report_error(err)
            self._notify_state()
            if self._notifications.items or self._notification_sent:
                try:
                    await self._sync_notifications()
                except HomeAssistantError as err:
                    self._report_error(err)

    @property
    def scene_names(self):
        return [scene["name"] for scene in self.scenes.values()]

    @property
    def selected_scene(self):
        return self.scenes[self.scene_id]["name"]

    async def restore_scene(self, scene_id):
        """Restore the selected layout without activating a display override."""
        async with self._lock:
            if self._stopped or scene_id not in self.scenes:
                return
            self._bind_scene(scene_id)
            self._notify_state()
            self._pending_slots.update(range(1, 6))
            if self._unsubscribe is not None:
                self._schedule_batch()

    @callback
    def add_state_listener(self, listener):
        self._state_listeners.add(listener)
        return lambda: self._state_listeners.discard(listener)

    @callback
    def _notify_state(self):
        for listener in tuple(self._state_listeners):
            listener()

    @property
    def rotation_step(self):
        if self.rotation_index is None:
            return None
        step = self.rotation[self.rotation_index]
        scene_id = step["scene_id"]
        return "Clock" if scene_id == CLOCK_STEP else self.scenes[scene_id]["name"]

    @property
    def rotation_enabled(self):
        """Persistent user intent, independent of the current runtime step."""
        return (self._entry.options.get(CONF_ROTATION_ENABLED) is True
                and self._entry.options.get(CONF_ROTATION_EPOCH, 0) == self._rotation_epoch)

    @property
    def rotation_pending(self):
        return self.rotation_enabled and not self.rotation_active and not self._stopped

    @callback
    def _set_rotation_enabled(self, enabled):
        # Only write on a change of intent, never on a rotation step or heartbeat.
        if (enabled and not self.rotation_enabled
                or not enabled and self._entry.options.get(CONF_ROTATION_ENABLED) is True):
            options = {**self._entry.options, CONF_ROTATION_ENABLED: enabled}
            if enabled:
                options[CONF_ROTATION_EPOCH] = self._rotation_epoch
            self.hass.config_entries.async_update_entry(self._entry, options=options)

    @callback
    def _stop_rotation(self, preserve_enabled=False):
        self._rotation_generation += 1
        if self._cancel_rotation is not None:
            self._cancel_rotation()
            self._cancel_rotation = None
        self.rotation_active = False
        self.rotation_index = None
        self.rotation_waiting = False
        self._rotation_next_index = 0
        if not preserve_enabled:
            self._set_rotation_enabled(False)
        self._notify_state()

    async def start_rotation(self):
        async with self._lock:
            if self._stopped or not self.available():
                raise HomeAssistantError("OrbDeck ESPHome actions are unavailable")
            if self.rotation_active:
                return
            if len(self.rotation) < 2:
                raise HomeAssistantError("Configure at least two rotation steps")
            await self._start_rotation_locked()

    async def _start_rotation_locked(self, restoring=False):
        """Start under the dispatcher lock; a failed restore remains pending."""
        self._rotation_generation += 1
        self.rotation_active = True
        self.rotation_index = None
        self.rotation_waiting = False
        self._rotation_next_index = 0
        try:
            await self._select_rotation_step()
            if not self._stopped:
                self._set_rotation_enabled(True)
                self._notify_state()
        except Exception:
            self._stop_rotation(preserve_enabled=restoring or self._stopped)
            raise

    async def stop_rotation(self):
        """Stop the playlist and return to the independent base clock."""
        async with self._lock:
            self._stop_rotation()
            if not self._stopped and self.available():
                await self._call("clear_scene_override", {})

    async def _select_rotation_step(self):
        """Check candidate conditions at the next step boundary, under the lock."""
        index = next_matching_step(self.rotation, self._rotation_next_index, self.hass.states.get)
        if index is None:
            # Clear indefinitely active manual scenes too when starting an
            # all-false playlist. Once waiting, no repeated device clears.
            if not self.rotation_waiting:
                await self._call("clear_scene_override", {})
                if self._stopped:
                    return
            self.rotation_index = None
            self.rotation_waiting = True
            self._schedule_rotation_advance(CONDITION_RETRY_SECONDS)
            return
        self.rotation_index = index
        self.rotation_waiting = False
        self._rotation_next_index = (index + 1) % len(self.rotation)
        await self._apply_rotation_step()

    async def _apply_rotation_step(self):
        step = self.rotation[self.rotation_index]
        scene_id, duration = step["scene_id"], step["duration"]
        if scene_id == CLOCK_STEP:
            await self._call("clear_scene_override", {})
        else:
            self._bind_scene(scene_id)
            # Keep the old override alive during preparation of the next scene.
            # The HA timer still uses the configured duration; the extra time
            # is only a bounded fail-safe against clock flashes at handoff.
            timeout = duration + ROTATION_HANDOFF_SECONDS
            if self.supports_atomic_rotation():
                await self._apply_widget_scene(timeout)
            else:
                await self._refresh()
                if self._stopped:
                    return
                await self._call("set_scene_override", {"face_name": "Widgets", "timeout_s": timeout})
        self._schedule_rotation_advance(duration)

    def _schedule_rotation_advance(self, duration):
        if self._stopped:
            return
        generation = self._rotation_generation

        async def advance(_now):
            await self._advance_rotation(generation)

        self._cancel_rotation = async_call_later(self.hass, duration, advance)
        self._notify_state()

    async def _advance_rotation(self, generation):
        async with self._lock:
            if self._stopped or not self.rotation_active or generation != self._rotation_generation:
                return
            self._cancel_rotation = None
            try:
                if not self.available():
                    raise HomeAssistantError("OrbDeck ESPHome actions are unavailable")
                await self._select_rotation_step()
            except Exception as err:
                self._stop_rotation(preserve_enabled=self._stopped)
                self._report_error(err)

    async def select_scene(self, name):
        """Explicit selection pushes the chosen layout and shows it indefinitely."""
        async with self._lock:
            if self._stopped or not self.available():
                raise HomeAssistantError("OrbDeck ESPHome actions are unavailable")
            scene_id = next((key for key, scene in self.scenes.items()
                             if scene["name"] == name), None)
            if scene_id is None:
                raise HomeAssistantError("Unknown OrbDeck scene")
            await self._activate_scene_locked(scene_id)

    async def activate_scene_id(self, scene_id):
        """Activate an explicitly chosen stable ID, not an ambiguous display name."""
        async with self._lock:
            if self._stopped or not self.available():
                raise HomeAssistantError("OrbDeck ESPHome actions are unavailable")
            if scene_id not in self.scenes:
                raise HomeAssistantError("Unknown OrbDeck scene")
            await self._activate_scene_locked(scene_id)

    async def activate_scene(self):
        """Reapply the selected scene even when the select value is unchanged."""
        async with self._lock:
            if self._stopped or not self.available():
                raise HomeAssistantError("OrbDeck ESPHome actions are unavailable")
            if self.scene_id not in self.scenes:
                raise HomeAssistantError("No OrbDeck scene selected")
            await self._activate_scene_locked(self.scene_id)

    async def _activate_scene_locked(self, scene_id):
        self._stop_rotation()
        self._bind_scene(scene_id)
        try:
            await self._refresh()
            await self._call("set_scene_override", {"face_name": "Widgets", "timeout_s": 0})
        finally:
            self._notify_state()

    @callback
    def _state_changed(self, event):
        if self._stopped:
            return
        self._pending_slots.update(self._entity_slots.get(event.data["entity_id"], ()))
        self._schedule_batch()

    @callback
    def _schedule_batch(self):
        # Fixed leading window, not a trailing debounce: continuous changes
        # cannot postpone delivery indefinitely.
        if (not self._stopped and self._pending_slots
            and self._cancel_batch is None and not self._flushing_events):
            self._cancel_batch = async_call_later(
                self.hass, EVENT_BATCH_SECONDS, self._flush_events
            )

    async def _flush_events(self, now):
        self._cancel_batch = None
        if self._stopped:
            return
        self._flushing_events = True
        try:
            async with self._lock:
                if self._stopped:
                    return
                slots = self._pending_slots
                self._pending_slots = set()
                if not self.available():
                    self._cleared.clear()
                    self._sent.clear()
                    return
                await self._refresh(slots=slots, query_history=False, force=False)
                self._had_error = False
        except HomeAssistantError as err:
            self._report_error(err)
        finally:
            self._flushing_events = False
            # Changes during an in-flight batch must not be lost.
            self._schedule_batch()

    def _report_error(self, err):
        self._cleared.clear()
        self._sent.clear()
        if not self._had_error:
            _LOGGER.warning("OrbDeck %s update failed: %s", self.prefix, err)
        self._had_error = True

    async def stop(self):
        self._stopped = True
        # Unloading/restarting HA is not a user request to turn rotation off.
        self._stop_rotation(preserve_enabled=True)
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None
        if self._unsubscribe_states is not None:
            self._unsubscribe_states()
            self._unsubscribe_states = None
        if self._unsubscribe_countdown is not None:
            self._unsubscribe_countdown()
            self._unsubscribe_countdown = None
        if self._cancel_batch is not None:
            self._cancel_batch()
            self._cancel_batch = None
        self._pending_slots.clear()
        if self._cancel_notification is not None:
            self._cancel_notification()
            self._cancel_notification = None
        async with self._lock:
            self._notifications.clear()
            if self._notification_sent and self.supports_notifications():
                try:
                    await self._call("clear_notification_scene", {})
                except Exception:
                    # The bounded lease still expires if the device is unreachable.
                    pass

    async def _tick(self, now):
        if self._stopped or self._lock.locked():
            return
        try:
            async with self._lock:
                if self._stopped:
                    return
                if not self.available():
                    self._cleared.clear()
                    self._sent.clear()
                    return
                if self.rotation_pending:
                    if len(self.rotation) < 2:
                        self._stop_rotation()
                        _LOGGER.warning("OrbDeck %s cannot restore rotation: fewer than two steps", self.prefix)
                    else:
                        try:
                            await self._start_rotation_locked(restoring=True)
                        except Exception as err:
                            # ESPHome may have registered actions before it is
                            # ready to accept calls. Retry on the next heartbeat.
                            self._report_error(err)
                            return
                        self._had_error = False
                        return
                await self._refresh(sample_history=True)
                if self._notifications.items or self._notification_sent:
                    await self._sync_notifications(sample_history=True)
            self._had_error = False
        except HomeAssistantError as err:
            self._report_error(err)

    @staticmethod
    def _scene_payload(batch, timeout):
        """Encode a bounded five-slot atomic scene for either widget bank."""
        data = {"widget_kinds": [], "widget_labels": [], "widget_values": [],
                "widget_units": [], "widget_colors": [], "widget_progress": [],
                "widget_counts": [], "widget_samples": [],
                "ttl_s": TTL_SECONDS, "timeout_s": timeout}
        for slot in range(1, 6):
            action, payload = batch.get(slot, ("clear_widget", {}))
            kind = ("clear" if action == "clear_widget" else
                    "empty:" + payload["mode"] if action == "set_empty_widget" else
                    "graph" if action == "set_graph_widget" else
                    "span_graph" if action == "set_span_graph_widget" else
                    "mdi_icon" if action == "set_mdi_widget" else payload["kind"])
            data["widget_kinds"].append(kind)
            data["widget_labels"].append(payload.get("label", ""))
            data["widget_values"].append(payload.get("empty_text", payload.get("value", "")))
            data["widget_units"].append(payload.get("unit", ""))
            data["widget_colors"].append(payload.get("color", "teal"))
            data["widget_progress"].append(payload.get("progress", -1))
            points = payload.get("samples", [])
            data["widget_counts"].append(len(points))
            data["widget_samples"].extend(points)
        return data

    async def _apply_widget_scene(self, timeout):
        """Collect all five slots, then commit a single firmware scene action."""
        batch = {}
        await self._refresh(batch=batch)
        if self._stopped:
            return
        data = self._scene_payload(batch, timeout)
        try:
            await self._call("set_widget_scene", data)
        except Exception:
            self._sent.clear()
            self._cleared.clear()
            self._reset_slots = set(range(1, 6))
            raise
        self._sent = {slot: pair for slot, pair in batch.items() if pair[0] != "clear_widget"}
        self._cleared = set(range(1, 6)) - self._sent.keys()
        self._reset_slots.clear()

    async def _refresh(self, sample_history=False, slots=None, query_history=True, force=True, batch=None):
        async def send(action, payload):
            if batch is not None:
                batch[payload["slot"]] = (action, payload)
            else:
                await self._send_widget(action, payload, force)

        async def clear(slot):
            if batch is not None:
                batch[slot] = ("clear_widget", {"slot": slot})
            else:
                await self._call("clear_widget", {"slot": slot})

        selected = tuple(range(1, 6) if slots is None else sorted(slots))
        forecast_entities = sorted({cfg["entity_id"] for i in selected
                             if (cfg := self.slots.get(str(i))) and cfg.get("kind") == "weather"
                             and cfg.get("weather_period", "current") in FORECAST_LABELS})
        forecasts = dict(zip(forecast_entities, await asyncio.gather(
            *(async_daily_forecast(self.hass, entity) for entity in forecast_entities))))
        calendar_slots = [(i, cfg) for i in selected
                          if (cfg := self.slots.get(str(i))) and cfg.get("kind") == "calendar"
                          and cfg.get("calendar_view", "next") != "next"]
        calendar_views = dict(zip((i for i, _ in calendar_slots), await asyncio.gather(
            *(async_calendar_view(self.hass, cfg["entity_id"], cfg["calendar_view"],
                cfg.get("calendar_period", "today"), cfg.get("label", ""),
                ellipsis=self.supports_calendar_ellipsis()) for _, cfg in calendar_slots))))
        today = None
        multi_source = None
        span_graph_source = None
        span_cfg = self.slots.get("1", {})
        span_graph_state = (self.hass.states.get(span_cfg["entity_id"])
                            if span_cfg.get("kind") == "span_graph" else None)
        for slot in selected:
            cfg = self.slots.get(str(slot))
            if cfg and cfg.get("kind") == "disabled" and self.supports_extended_widgets():
                await send("set_empty_widget", {
                    "slot": slot, "mode": cfg.get("empty_mode", "no_data"),
                    "empty_text": cfg.get("empty_text", ""), "ttl_s": TTL_SECONDS,
                })
                self._cleared.discard(slot)
                continue
            if not cfg or cfg.get("kind") == "disabled":
                if slot not in self._cleared:
                    await clear(slot)
                    self._cleared.add(slot)
                    self._sent.pop(slot, None)
                self._reset_slots.discard(slot)
                continue
            if cfg["kind"] == "countdown":
                entity = cfg.get("entity_id")
                fields = countdown_fields(cfg, self.hass.states.get(entity) if entity else None,
                                          getattr(self.hass.config, "time_zone", "UTC"))
                if fields is None:
                    if self.supports_extended_widgets():
                        await send("set_empty_widget", {"slot": slot, "mode": "no_data",
                                   "empty_text": "", "ttl_s": TTL_SECONDS})
                    elif slot not in self._cleared:
                        await clear(slot)
                        self._cleared.add(slot)
                        self._sent.pop(slot, None)
                    continue
                self._cleared.discard(slot)
                color = cfg.get("color", "teal")
                if not self.supports_extended_widgets():
                    color = legacy_color(color)
                await send("set_widget_style", {"slot": slot, "kind": "sensor", **fields,
                           "color": color, "progress": -1, "ttl_s": TTL_SECONDS})
                continue
            if cfg["kind"] == "analog":
                fields = clock_payload(cfg, getattr(self.hass.config, "time_zone", "UTC"))
                if fields is None:
                    if self.supports_extended_widgets():
                        await send("set_empty_widget", {"slot": slot, "mode": "no_data",
                                   "empty_text": "", "ttl_s": TTL_SECONDS})
                    elif slot not in self._cleared:
                        await clear(slot)
                        self._cleared.add(slot)
                        self._sent.pop(slot, None)
                    continue
                self._cleared.discard(slot)
                if self.supports_analog():
                    await send("set_analog_widget", {"slot": slot, "kind": "analog",
                               **fields, "ttl_s": TTL_SECONDS})
                else:
                    # Do not send an unknown kind to an older atomic-scene receiver.
                    if self.supports_extended_widgets():
                        await send("set_empty_widget", {"slot": slot, "mode": "custom",
                                   "empty_text": "UPDATE", "ttl_s": TTL_SECONDS})
                    else:
                        await send("set_widget_style", {"slot": slot, "kind": "sensor",
                                   "label": "CLOCK", "value": "UPDATE", "unit": "",
                                   "progress": -1, "color": legacy_color(fields["color"]), "ttl_s": TTL_SECONDS})
                continue
            if cfg["kind"] == "date":
                if today is None:
                    today = datetime.now(ZoneInfo(self.hass.config.time_zone)).date()
                if cfg.get("date_view") == "month" and self.supports_calendar_layouts():
                    fields = month_fields(today, cfg.get("date_language", "auto"), getattr(self.hass.config, "language", "en"))
                    await send("set_calendar_layout", {"slot": slot, "kind": "month", **fields,
                               "color": cfg.get("color", "teal"), "ttl_s": TTL_SECONDS})
                    continue
                fields = date_fields(today, cfg.get("date_language", "auto"), getattr(self.hass.config, "language", "en"))
                color = cfg.get("color", "teal")
                if not self.supports_extended_widgets():
                    color = legacy_color(color)
                await send("set_widget_style", {"slot": slot, "kind": "sensor", **fields,
                                                "color": color, "progress": -1, "ttl_s": TTL_SECONDS})
                continue
            kind = cfg["kind"]
            if kind == "text":
                entity = cfg.get("entity_id", "")
                state = self.hass.states.get(entity) if entity else None
                raw = state.state if state is not None else (cfg.get("label", "") if not entity else None)
                text = single_orb_text(raw) if raw is not None and (not entity or raw not in ("unknown", "unavailable")) else ""
                color = cfg.get("color", "teal")
                if not text:
                    if self.supports_extended_widgets():
                        await send("set_empty_widget", {"slot": slot, "mode": "no_data",
                                   "empty_text": "", "ttl_s": TTL_SECONDS})
                    elif slot not in self._cleared:
                        await clear(slot)
                        self._cleared.add(slot)
                        self._sent.pop(slot, None)
                    continue
                self._cleared.discard(slot)
                progress = -1
                if self.supports_text():
                    action, widget_kind, value = "set_text_widget", "text", text
                    if self.supports_formatted_text():
                        progress = text_layout_progress(cfg)
                        if progress != -1:
                            action = "set_formatted_text_widget"
                elif self.supports_large_widgets():
                    action, widget_kind, value = "set_large_widget", "large", pixel_text(text, 8, "--", suffix="...")
                else:
                    action, widget_kind, value = "set_widget_style", "sensor", pixel_text(text, 8, "--", suffix="...")
                if not self.supports_extended_widgets():
                    color = legacy_color(color)
                await send(action, {"slot": slot, "kind": widget_kind, "label": "TEXT",
                           "value": value, "unit": "", "color": color, "progress": progress,
                           "ttl_s": TTL_SECONDS})
                continue
            if kind in ("span_text", "span_value"):
                # One source snapshot for the five panels of this refresh.
                if multi_source is None:
                    entity = cfg["entity_id"]
                    state = self.hass.states.get(entity) if entity else None
                    raw = state.state if state is not None else (cfg.get("label", "") if not entity else None)
                    numeric = kind == "span_value"
                    chars = (multi_orb_chars(raw, numeric=numeric, decimals=cfg.get("decimals", 0),
                                                  alignment=cfg.get("text_alignment", "center"))
                             if raw is not None and (not entity or raw not in ("unknown", "unavailable")) else None)
                    color = cfg.get("color", "teal")
                    if numeric and chars is not None:
                        _, color = resolve_style(cfg, raw, finite_number(raw))
                    if not self.supports_extended_widgets():
                        color = legacy_color(color)
                    text = pixel_text(raw, 32) if kind == "span_text" and chars is not None else ""
                    multi_source = (chars, color, text)
                chars, color, text = multi_source
                mode = cfg.get("marquee_mode", "auto")
                formatted = self.supports_formatted_text() if kind == "span_text" else False
                scroll = bool(text) and mode != "off" and (len(text) > 5 or (mode == "always" and formatted))
                if scroll and self.supports_marquee():
                    progress = (marquee_progress(cfg) if formatted and
                                (len(text) <= 5 or cfg.get("marquee_speed", "normal") != "normal") else -1)
                    self._cleared.discard(slot)
                    await send("set_formatted_text_widget" if progress != -1 else "set_marquee_widget",
                               {"slot": slot, "kind": "marquee", "label": "TEXT", "value": text,
                                "unit": "", "color": color, "progress": progress, "ttl_s": TTL_SECONDS})
                    continue
                char = chars[slot - 1] if chars is not None else " "
                if char == " ":
                    if self.supports_extended_widgets():
                        await send("set_empty_widget", {"slot": slot,
                                   "mode": "no_data" if chars is None and slot == 3 else "blank",
                                   "empty_text": "", "ttl_s": TTL_SECONDS})
                    elif slot not in self._cleared:
                        await clear(slot)
                        self._cleared.add(slot)
                        self._sent.pop(slot, None)
                    continue
                self._cleared.discard(slot)
                large = self.supports_large_widgets()
                await send("set_large_widget" if large else "set_widget_style",
                           {"slot": slot, "kind": "large" if large else "sensor",
                            "label": "VALUE" if kind == "span_value" else "TEXT",
                            "value": char, "unit": "", "color": color,
                            "progress": -1, "ttl_s": TTL_SECONDS})
                continue
            state = span_graph_state if kind == "span_graph" else self.hass.states.get(cfg["entity_id"])
            if kind == "calendar":
                ellipsis = self.supports_calendar_ellipsis()
                view = cfg.get("calendar_view", "next")
                if view != "next":
                    fields = calendar_views[slot]
                    if fields and fields["kind"] == "agenda" and not self.supports_calendar_layouts():
                        fields = calendar_fields(state, ZoneInfo(self.hass.config.time_zone),
                                                cfg.get("label", ""), ellipsis=ellipsis)
                    if fields and fields.get("kind") == "agenda":
                        await send("set_calendar_layout", {"slot": slot, **fields,
                                   "color": cfg.get("color", "teal"), "ttl_s": TTL_SECONDS})
                        continue
                    if fields:
                        fields = {k: v for k, v in fields.items() if k not in ("kind", "progress")}
                else:
                    fields = calendar_fields(state, ZoneInfo(self.hass.config.time_zone), cfg.get("label", ""), ellipsis=ellipsis)
                if fields is None:
                    if self.supports_extended_widgets():
                        await send("set_empty_widget", {"slot": slot, "mode": "no_data", "empty_text": "", "ttl_s": TTL_SECONDS})
                    else:
                        await clear(slot)
                        self._sent.pop(slot, None)
                else:
                    color = cfg.get("color", "teal")
                    if not self.supports_extended_widgets():
                        color = legacy_color(color)
                    await send("set_calendar_widget" if ellipsis else "set_widget_style",
                               {"slot": slot, "kind": "sensor", **fields,
                                "color": color, "progress": -1, "ttl_s": TTL_SECONDS})
                continue
            period = cfg.get("weather_period", "current")
            if kind == "weather" and period in FORECAST_LABELS:
                forecast = forecasts.get(cfg["entity_id"], {}).get(period)
                if forecast is None or state is None or state.state in ("unknown", "unavailable"):
                    if self.supports_extended_widgets():
                        await send("set_empty_widget", {"slot": slot, "mode": "no_data", "empty_text": "", "ttl_s": TTL_SECONDS})
                    else:
                        await clear(slot)
                        self._sent.pop(slot, None)
                    continue
                state = SimpleNamespace(state=forecast["state"], attributes=forecast["attributes"], name=state.name)
            raw_value = state.attributes.get("temperature") if state and kind == "weather" else state.state if state else None
            number = finite_number(raw_value)
            if (state is None or state.state in ("unknown", "unavailable")
                or (kind in ("gauge", "progress", "graph", "weather", "span_progress", "span_graph") and number is None)):
                # Do not keep refreshing the previous value's TTL.
                self._history[slot].clear()
                self._recorder_cache.pop(slot, None)
                self._sent.pop(slot, None)
                if slot in self._reset_slots:
                    await clear(slot)
                    self._reset_slots.discard(slot)
                continue
            condition, condition_label = WEATHER_CONDITIONS.get(state.state, (0, "WEATHER"))
            label = pixel_text(cfg.get("label") or (FORECAST_LABELS.get(period, condition_label) if kind == "weather" else state.name), 10, "SENSOR")
            unit = pixel_text(cfg.get("unit") or state.attributes.get("temperature_unit" if kind == "weather" else "unit_of_measurement") or "", 7)
            custom_text, color = resolve_style(cfg, state.state, number)
            if not self.supports_extended_widgets():
                color = legacy_color(color)
            payload = {
                "slot": slot, "label": label,
                "value": (pixel_text(custom_text, 8, "--") if custom_text is not None
                          else pixel_value(raw_value, cfg.get("decimals", 1))),
                "unit": unit, "color": color, "ttl_s": TTL_SECONDS,
            }
            if kind == "weather":
                if self.supports_weather():
                    await send("set_weather_widget", {**payload, "kind": "weather", "progress": condition})
                else:
                    await send("set_widget_style", {**payload, "kind": "sensor", "progress": -1})
                continue
            if kind == "span_progress":
                total = percent(number, cfg["minimum"], cfg["maximum"])
                segment = max(0, min(100, total * 5 - (slot - 1) * 100))
                if self.supports_span_progress():
                    value = f"{total}%" if slot == 3 else str(segment)
                    await send("set_span_progress_widget", {**payload, "kind": "span_progress",
                               "value": value, "unit": "", "progress": segment})
                else:
                    await send("set_widget_style", {**payload, "kind": "progress",
                               "value": str(total), "unit": "%", "progress": total})
                continue
            if kind == "large":
                if self.supports_large_widgets():
                    await send("set_large_widget", {**payload, "kind": "large", "progress": -1})
                else:
                    await send("set_widget_style", {**payload, "kind": "sensor", "progress": -1})
                continue
            if kind == "sensor" and self.supports_mdi_widgets():
                mask = mdi_bitmap(cfg.get("icon"))
                if mask is not None:
                    await send("set_mdi_widget", {**payload, "samples": mask})
                    continue
            if kind == "sensor" and (icon := WIDGET_ICONS.get(cfg.get("icon", "none"), 0)) and self.supports_icon_widgets():
                await send("set_icon_widget", {**payload, "kind": "icon", "progress": icon})
                continue
            if kind == "span_graph":
                if span_graph_source is None:
                    # Slot 1 owns the shared history and Recorder cache.
                    history = self._history[1]
                    if sample_history:
                        history.append(number)
                    minutes = cfg.get("graph_minutes", DEFAULT_GRAPH_MINUTES)
                    cached_at, recorded = self._recorder_cache.get(1, (float("-inf"), []))
                    interval = 60 if minutes <= 60 else 300
                    if query_history and time.monotonic() - cached_at >= interval:
                        recorded = await async_graph_history(self.hass, cfg["entity_id"], minutes)
                        self._recorder_cache[1] = (time.monotonic(), recorded)
                    raw = recorded or list(history)
                    samples = normalize_history(raw, cfg["minimum"], cfg["maximum"], cfg.get("graph_auto_scale", True))
                    span_graph_source = (samples, split_span_graph(samples), payload)
                samples, segments, shared = span_graph_source
                if segments and self.supports_span_graph():
                    # Only the middle panel displays the live value; keep the outer
                    # payloads stable unless their history or color changes.
                    segment_payload = {**shared, "slot": slot}
                    if slot != 3:
                        segment_payload.update(label="GRAPH", value="-", unit="")
                    await send("set_span_graph_widget", {**segment_payload, "samples": segments[slot - 1]})
                elif slot == 3:
                    if samples:
                        await send("set_graph_widget", {**shared, "slot": slot, "samples": samples})
                    else:
                        await send("set_widget_style", {**shared, "slot": slot, "kind": "sensor", "progress": -1})
                else:
                    if self.supports_extended_widgets():
                        await send("set_empty_widget", {"slot": slot, "mode": "blank",
                                   "empty_text": "", "ttl_s": TTL_SECONDS})
                    elif slot not in self._cleared:
                        await clear(slot)
                        self._cleared.add(slot)
                        self._sent.pop(slot, None)
                    continue
                self._cleared.discard(slot)
                continue
            if kind == "graph":
                history = self._history[slot]
                if sample_history:
                    history.append(number)
                minutes = cfg.get("graph_minutes", DEFAULT_GRAPH_MINUTES)
                cached_at, recorded = self._recorder_cache.get(slot, (float("-inf"), []))
                # At most one query per minute for short windows, five minutes
                # for longer windows; the current value still refreshes every tick.
                interval = 60 if minutes <= 60 else 300
                if query_history and time.monotonic() - cached_at >= interval:
                    recorded = await async_graph_history(
                        self.hass, cfg["entity_id"], minutes
                    )
                    self._recorder_cache[slot] = (time.monotonic(), recorded)
                source = "recorder" if recorded else "live RAM fallback"
                raw = recorded or list(history)
                if (recorded or slot in self._recorder_cache) and self._graph_sources.get(slot) != source:
                    self._graph_sources[slot] = source
                    if recorded:
                        _LOGGER.info("OrbDeck %s slot %s (%s): Recorder history, %s min, %s samples, range %s to %s",
                                     self.prefix, slot, cfg["entity_id"], minutes,
                                     len(raw), min(raw), max(raw))
                    else:
                        _LOGGER.warning("OrbDeck %s slot %s (%s): no usable Recorder history for %s min; using live RAM fallback",
                                        self.prefix, slot, cfg["entity_id"], minutes)
                samples = normalize_history(
                    raw, cfg["minimum"], cfg["maximum"], cfg.get("graph_auto_scale", True)
                )
                if len(samples) >= 2:
                    _LOGGER.debug("OrbDeck %s slot %s: source=%s raw range=%s..%s normalized=%s",
                                  self.prefix, slot, source, min(raw), max(raw), samples)
                    await send("set_graph_widget", {**payload, "samples": samples})
                    continue
                # A single observation is not a history; show a normal value first.
                kind = "sensor"
            progress = (percent(number, cfg["minimum"], cfg["maximum"])
                        if kind in ("gauge", "progress") else -1)
            await send("set_widget_style", {**payload, "kind": kind, "progress": progress})

    async def show_notification(self, **data):
        """Create or replace one transient notification without changing selection."""
        async with self._lock:
            if self._stopped or not self.supports_notifications():
                raise HomeAssistantError("Update OrbDeck firmware and connect the device for notifications")
            try:
                self._notifications.put(data, self.scenes, time.monotonic())
            except ValueError as err:
                raise HomeAssistantError(str(err)) from err
            await self._sync_notifications()

    async def dismiss_notification(self, notification_id=None):
        """Dismiss one ID, or all IDs if None. Leave rotation untouched."""
        async with self._lock:
            if self._stopped:
                raise HomeAssistantError("OrbDeck is not loaded")
            if notification_id is None:
                self._notifications.clear()
            else:
                try:
                    self._notifications.dismiss(notification_id)
                except ValueError as err:
                    raise HomeAssistantError(str(err)) from err
            await self._sync_notifications()

    def _schedule_notification_expiry(self):
        if self._cancel_notification is not None:
            self._cancel_notification()
            self._cancel_notification = None
        deadline = self._notifications.deadline()
        if deadline is not None and not self._stopped:
            self._cancel_notification = async_call_later(
                self.hass, max(0, deadline - time.monotonic()), self._expire_notifications)

    async def _expire_notifications(self, _now):
        async with self._lock:
            if self._stopped:
                return
            try:
                await self._sync_notifications()
            except HomeAssistantError as err:
                self._report_error(err)

    async def _sync_notifications(self, sample_history=False):
        """Publish the winner with a renewable lease; must hold the dispatcher lock."""
        try:
            while not self._stopped:
                now = time.monotonic()
                item = self._notifications.winner(now, self.scenes)
                if item is None:
                    self._notification_render = None
                    self._notification_render_token = None
                    if self._notification_sent:
                        await self._call("clear_notification_scene", {})
                        self._notification_sent = False
                    return
                if not self.supports_notifications():
                    raise HomeAssistantError("OrbDeck notification transport is unavailable")
                if item["content_type"] == "text":
                    cfg = {"kind": "span_text", "entity_id": "", "label": item["message"],
                           "color": item["color"]}
                    slots = {str(i): dict(cfg) for i in range(1, 6)}
                else:
                    slots = self.scenes[item["scene"]]["slots"]
                # Render in a separate context: no mutation of selected scene,
                # rotation, regular subscriptions, history or sent signatures.
                render = self._notification_render
                if (render is None or self._notification_render_token != item["token"]
                        or render.slots != slots):
                    render = copy(self)
                    render.slots = dict(slots)
                    render._history = {i: deque(maxlen=32) for i in range(1, 6)}
                    render._recorder_cache = {}
                    render._graph_sources = {}
                    render._notification_render = None
                    self._notification_render = render
                    self._notification_render_token = item["token"]
                render._sent = {}
                render._cleared = set()
                render._reset_slots = set(range(1, 6))
                batch = {}
                await render._refresh(batch=batch, sample_history=sample_history)
                if self._stopped:
                    return
                now = time.monotonic()
                # Slow history queries must not present an expired notification.
                if self._notifications.winner(now, self.scenes) is not item:
                    continue
                remaining = item["expires"] - now if item["expires"] is not None else LEASE_SECONDS
                lease = max(1, min(LEASE_SECONDS, ceil(remaining)))
                payload = self._scene_payload(batch, lease)
                payload["notification_token"] = item["token"]
                await self._call("set_notification_scene", payload)
                self._notification_sent = True
                return
        finally:
            self._schedule_notification_expiry()

    async def return_to_clock(self):
        async with self._lock:
            self._stop_rotation()
            if self._stopped or not self.available():
                raise HomeAssistantError("OrbDeck ESPHome actions are unavailable")
            # Deliberately do not dismiss a higher-priority notification.
            await self._call("clear_scene_override", {})
