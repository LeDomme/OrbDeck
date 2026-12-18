"""Shared persistent API sources; one request per source, independent of devices."""
import asyncio
from datetime import timedelta
import time
from uuid import UUID, uuid4

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .source_data import (MAX_SOURCES, normalize_source, public_source,
                          field_values, discover_paths, header_values)
from .source_http import fetch_document

SOURCES_KEY = "orbdeck.api_sources"


class SourceRegistry:
    def __init__(self, hass, catalog):
        self.hass = hass
        self.catalog = catalog
        self.revision = uuid4().hex
        self.values = {}
        self.status = {}
        self.due = {}
        self.entities = {}
        self.add_entities = None
        self.lock = catalog.lock
        self.poll_lock = asyncio.Lock()
        self.network = asyncio.Semaphore(4)
        self.last_test = float("-inf")
        self.cancel_tick = None
        self.stopped = False

    @property
    def sources(self):
        return self.catalog.data.get("api_sources", {})

    @property
    def entity_hints(self):
        return self.catalog.data.get("api_entity_ids", {})

    async def initialize(self):
        # The shared private catalog is the single source of truth after
        # migration. Keep the legacy store untouched for recovery, never
        # re-import it after the migration marker (even if now empty).
        async with self.lock:
            migrated = "api_sources" in self.catalog.data
            stored = None if migrated else await Store(
                self.hass, 1, SOURCES_KEY, private=True, atomic_writes=True).async_load()
            try:
                sources = self.sources if migrated else (
                    stored["sources"] if stored is not None else {})
                if not isinstance(sources, dict) or len(sources) > MAX_SOURCES:
                    raise ValueError()
                all_fields = set()
                for key, source in sources.items():
                    if not isinstance(key, str) or len(key) != 32 or UUID(key).hex != key:
                        raise ValueError()
                    if source["id"] != key:
                        raise ValueError()
                    mode = "keep" if source.get("needs_headers") else "replace"
                    normalized = normalize_source({**source, "headers_mode": mode}, source)
                    if normalized != source or (source.get("needs_headers") and source["headers"]):
                        raise ValueError()
                    for field in source["fields"]:
                        identity = field["id"]
                        if len(identity) != 32 or UUID(identity).hex != identity or identity in all_fields:
                            raise ValueError()
                        all_fields.add(identity)
                hints = self.entity_hints
                if (not isinstance(hints, dict) or not set(hints) <= all_fields
                        or any(value != "sensor.orbdeck_api_" + key for key, value in hints.items())):
                    raise ValueError()
            except (TypeError, ValueError, KeyError, AttributeError):
                raise HomeAssistantError("Invalid OrbDeck API source store; restore a backup.") from None
            if not migrated:
                await self.catalog._persist({**self.catalog.data, "api_sources": sources,
                                             "api_entity_ids": {}})
        self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self.stop)

    async def stop(self, _event):
        self.stopped = True
        if self.cancel_tick:
            self.cancel_tick()
            self.cancel_tick = None

    def snapshot(self):
        registry = er.async_get(self.hass)
        sources = []
        for source in self.sources.values():
            item = public_source(source)
            item["fields"] = [
                {**field, "entity_id": registry.async_get_entity_id("sensor", DOMAIN, "api_" + field["id"]) or self.entity_hints.get(field["id"]),
                 "value": self.values.get(field["id"])}
                for field in source["fields"]
            ]
            item["status"] = ("HTTP headers required; edit this source to configure them."
                              if source.get("needs_headers") else
                              self.status.get(source["id"], "Waiting for first update"))
            sources.append(item)
        return {"revision": self.revision, "sources": sources}

    def attach(self, add_entities):
        if self.add_entities is not None:
            return
        self.add_entities = add_entities
        self._sync_entities()
        self.cancel_tick = async_track_time_interval(self.hass, self.tick, timedelta(seconds=15))
        self.hass.async_create_background_task(self.tick(), "OrbDeck API initial refresh")

    def _sync_entities(self):
        if self.add_entities is None:
            return
        from .sensor import ApiSourceSensor
        new = []
        for source in self.sources.values():
            for field in source["fields"]:
                identity = field["id"]
                if identity not in self.entities:
                    entity = ApiSourceSensor(self, source, field)
                    # Portable imports use a reserved, field-ID-based entity
                    # name. Existing entity registry IDs always take priority.
                    if identity in self.entity_hints:
                        registry = er.async_get(self.hass)
                        entity.entity_id = (registry.async_get_entity_id(
                            "sensor", DOMAIN, "api_" + identity) or self.entity_hints[identity])
                    self.entities[identity] = entity
                    new.append(entity)
                else:
                    self.entities[identity].configure(source, field)
        if new:
            self.add_entities(new)

    async def _remove_fields(self, removed):
        registry = er.async_get(self.hass)
        for identity in removed:
            self.values.pop(identity, None)
            entity = self.entities.pop(identity, None)
            if entity is not None and entity.live:
                await entity.async_remove(force_remove=True)
            entity_id = registry.async_get_entity_id("sensor", DOMAIN, "api_" + identity)
            if entity_id is not None:
                registry.async_remove(entity_id)

    def _previous(self, source_id):
        if source_id is None:
            return None
        if source_id not in self.sources:
            raise ValueError("Source no longer exists.")
        return self.sources[source_id]

    async def _persist(self, sources):
        remaining = {f["id"] for source in sources.values() for f in source["fields"]}
        hints = {key: value for key, value in self.entity_hints.items() if key in remaining}
        await self.catalog._persist({**self.catalog.data, "api_sources": sources,
                                     "api_entity_ids": hints})
        self.revision = uuid4().hex

    def publish_import(self):
        """Refresh sensors only after the combined catalog is committed."""
        self.revision = uuid4().hex
        self._sync_entities()

    async def save(self, source_id, data, revision):
        async with self.lock:
            if revision != self.revision:
                raise ValueError("Sources changed. Reload before saving.")
            previous = self._previous(source_id)
            if previous is None and len(self.sources) >= MAX_SOURCES:
                raise ValueError("At most 16 API sources are supported.")
            source = normalize_source(data, previous)
            if any(s["name"].casefold() == source["name"].casefold() and key != source["id"]
                   for key, s in self.sources.items()):
                raise ValueError("Source names must be unique.")
            next_sources = {**self.sources, source["id"]: source}
            old_fields = {f["id"] for f in previous["fields"]} if previous else set()
            new_fields = {f["id"] for f in source["fields"]}
            await self._persist(next_sources)
            await self._remove_fields(old_fields - new_fields)
            self.status[source["id"]] = "Waiting for update"
            self.due[source["id"]] = 0
            for identity in new_fields:
                self.values.pop(identity, None)
            self._sync_entities()
            for identity in new_fields:
                if identity in self.entities:
                    self.entities[identity].refresh()
            if self.add_entities is not None:
                self.hass.async_create_background_task(self.tick(), "OrbDeck API refresh after save")
            return self.snapshot()

    async def delete(self, source_id, revision):
        async with self.lock:
            if revision != self.revision:
                raise ValueError("Sources changed. Reload before deleting.")
            source = self._previous(source_id)
            if source is None:
                raise ValueError("Choose a saved source.")
            next_sources = {key: value for key, value in self.sources.items() if key != source_id}
            await self._persist(next_sources)
            self.status.pop(source_id, None)
            self.due.pop(source_id, None)
            await self._remove_fields({field["id"] for field in source["fields"]})
            return self.snapshot()

    async def test(self, source_id, data):
        previous = self._previous(source_id)
        source = normalize_source(data, previous)
        if source.get("needs_headers"):
            raise ValueError("Configure or explicitly clear the required HTTP headers first.")
        now = time.monotonic()
        if now - self.last_test < 2:
            raise ValueError("Wait two seconds before another test.")
        self.last_test = now
        async with self.network:
            document, error = await fetch_document(source)
        if error:
            return {"status": error, "paths": [], "values": []}
        values = field_values(document, source)
        return {"status": "OK", "paths": discover_paths(document, header_values(source["headers"])),
                "values": [{"name": f["name"], "value": values[f["id"]]} for f in source["fields"]]}

    async def tick(self, _now=None):
        if self.stopped or self.poll_lock.locked():
            return
        async with self.poll_lock:
            now = time.monotonic()
            due = [source for key, source in self.sources.items()
                   if not source.get("needs_headers") and now >= self.due.get(key, 0)]
            await asyncio.gather(*(self._poll(source) for source in due))

    async def _poll(self, source):
        key = source["id"]
        async with self.network:
            if self.stopped or self.sources.get(key) is not source:
                return
            document, error = await fetch_document(source)
        if self.stopped or self.sources.get(key) is not source:
            return
        values = {} if error else field_values(document, source)
        self.status[key] = error or ("OK" if all(v is not None for v in values.values()) else "Some fields unavailable")
        self.due[key] = time.monotonic() + source["interval"]
        for field in source["fields"]:
            identity = field["id"]
            self.values[identity] = values.get(identity)
            if identity in self.entities:
                self.entities[identity].refresh()
