"""Deliver configured HA state through existing ESPHome services."""

import asyncio
from collections import deque
from datetime import timedelta
import logging
import time

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_time_interval

from .const import CONF_PREFIX, CONF_SLOTS, POLL_SECONDS, REQUIRED_ACTIONS, TTL_SECONDS, DEFAULT_GRAPH_MINUTES
from .formatting import finite_number, normalize_history, percent, pixel_text, pixel_value
from .history import async_graph_history
from .styles import resolve_style

_LOGGER = logging.getLogger(__name__)


class OrbDeckDispatcher:
    """Own one device's periodic updates and serialize API writes."""

    def __init__(self, hass, entry):
        self.hass = hass
        self.prefix = entry.data[CONF_PREFIX]
        self.slots = dict(entry.options.get(CONF_SLOTS, {}))
        self._lock = asyncio.Lock()
        self._stopped = False
        self._unsubscribe = None
        self._cleared = set()
        self._history = {i: deque(maxlen=32) for i in range(1, 6)}
        self._had_error = False
        self._recorder_cache = {}
        self._graph_sources = {}

    def available(self):
        return all(self.hass.services.has_service("esphome", f"{self.prefix}_{a}")
                   for a in REQUIRED_ACTIONS)

    async def _call(self, action, data):
        await self.hass.services.async_call(
            "esphome", f"{self.prefix}_{action}", data, blocking=True
        )

    def start(self):
        # Wait for native ESPHome services on HA startup; no direct connection.
        self._unsubscribe = async_track_time_interval(
            self.hass, self._tick, timedelta(seconds=POLL_SECONDS)
        )

    async def stop(self):
        self._stopped = True
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None
        async with self._lock:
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
                    return
                await self._refresh(sample_history=True)
            self._had_error = False
        except HomeAssistantError as err:
            self._cleared.clear()
            if not self._had_error:
                _LOGGER.warning("OrbDeck %s update failed: %s", self.prefix, err)
            self._had_error = True

    async def _refresh(self, sample_history=False):
        for slot in range(1, 6):
            cfg = self.slots.get(str(slot))
            if not cfg:
                if slot not in self._cleared:
                    await self._call("clear_widget", {"slot": slot})
                    self._cleared.add(slot)
                continue
            state = self.hass.states.get(cfg["entity_id"])
            kind = cfg["kind"]
            number = finite_number(state.state) if state else None
            if (state is None or state.state in ("unknown", "unavailable")
                or (kind in ("gauge", "progress", "graph") and number is None)):
                # Do not keep refreshing the previous value's TTL.
                self._history[slot].clear()
                self._recorder_cache.pop(slot, None)
                continue
            label = pixel_text(cfg.get("label") or state.name, 10, "SENSOR")
            unit = pixel_text(cfg.get("unit") or state.attributes.get("unit_of_measurement") or "", 7)
            custom_text, color = resolve_style(cfg, state.state, number)
            payload = {
                "slot": slot, "label": label,
                "value": (pixel_text(custom_text, 8, "--") if custom_text is not None
                          else pixel_value(state.state, cfg.get("decimals", 1))),
                "unit": unit, "color": color, "ttl_s": TTL_SECONDS,
            }
            if kind == "graph":
                history = self._history[slot]
                if sample_history:
                    history.append(number)
                minutes = cfg.get("graph_minutes", DEFAULT_GRAPH_MINUTES)
                cached_at, recorded = self._recorder_cache.get(slot, (float("-inf"), []))
                # At most one query per minute for short windows, five minutes
                # for longer windows; the current value still refreshes every tick.
                interval = 60 if minutes <= 60 else 300
                if time.monotonic() - cached_at >= interval:
                    recorded = await async_graph_history(
                        self.hass, cfg["entity_id"], minutes
                    )
                    self._recorder_cache[slot] = (time.monotonic(), recorded)
                source = "recorder" if recorded else "live RAM fallback"
                raw = recorded or list(history)
                if self._graph_sources.get(slot) != source:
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
                    await self._call("set_graph_widget", {**payload, "samples": samples})
                    continue
                # A single observation is not a history; show a normal value first.
                kind = "sensor"
            progress = (percent(number, cfg["minimum"], cfg["maximum"])
                        if kind in ("gauge", "progress") else -1)
            await self._call("set_widget_style", {**payload, "kind": kind, "progress": progress})

    async def show(self, timeout_s):
        async with self._lock:
            if self._stopped or not self.available():
                raise HomeAssistantError("OrbDeck ESPHome actions are unavailable")
            if not self.slots:
                raise HomeAssistantError("Configure at least one OrbDeck widget first")
            await self._refresh()
            await self._call("set_scene_override", {"face_name": "Widgets", "timeout_s": timeout_s})

    async def return_to_clock(self):
        async with self._lock:
            if self._stopped or not self.available():
                raise HomeAssistantError("OrbDeck ESPHome actions are unavailable")
            # Deliberately do not dismiss a higher-priority notification.
            await self._call("clear_scene_override", {})
