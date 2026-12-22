"""Shared HA-side scene library; old config-entry layouts remain untouched."""
import asyncio
from copy import deepcopy
import logging

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

from .const import DOMAIN, CONF_ROTATION_ENABLED, CONF_ROTATION_EPOCH
from .editor_data import options_revision
from .scenes import merge_legacy_entries, map_legacy_scene
from .rotation_library import (NO_ROTATION, migrate_rotations, effective_rotation,
                               validate_definition, prune_deleted_scenes)

CATALOG_KEY = "orbdeck.scene_catalog"
_LOGGER = logging.getLogger(__name__)


class SceneCatalog:
    def __init__(self, hass):
        self.hass = hass
        self.store = Store(hass, 1, CATALOG_KEY, private=True, atomic_writes=True)
        self.data = {"scenes": {}, "imports": {}}
        self.lock = asyncio.Lock()
        self.on_change = None
        self._write_uncertain = False

    @property
    def scenes(self):
        return deepcopy(self.data["scenes"])

    @property
    def revision(self):
        return options_revision({"scenes": self.data["scenes"]})

    def legacy_id(self, entry_id, scene_id):
        return map_legacy_scene(self.data, entry_id, scene_id)

    def rotation(self, entry):
        return effective_rotation(self.data, entry.entry_id)

    def rotation_epoch(self, entry):
        return self.data.get("rotation_epochs", {}).get(entry.entry_id, 0)

    @property
    def rotations(self):
        return deepcopy(self.data.get("rotations", {}))

    @property
    def rotation_revision(self):
        return options_revision({"scenes": self.data["scenes"],
                                 "rotations": self.data.get("rotations", {}),
                                 "assignments": self.data.get("rotation_assignments", {})})

    def assigned_rotation(self, entry_id):
        return self.data.get("rotation_assignments", {}).get(entry_id)

    def rotation_name(self, entry_id):
        return self.data.get("rotations", {}).get(self.assigned_rotation(entry_id), {}).get("name", NO_ROTATION)

    def _entries(self):
        return self.hass.config_entries.async_entries(DOMAIN)

    async def _publish_rotations(self, data, after_persist=None):
        previous = self.data
        if data == previous:
            return
        # Persist an invalidation epoch in the same atomic write as the
        # changed playlist. A crash before entry-option updates must not
        # restore the previous enable intent against a different playlist.
        changed = [entry for entry in self._entries()
                   if effective_rotation(previous, entry.entry_id) != effective_rotation(data, entry.entry_id)]
        for entry in changed:
            data.setdefault("rotation_epochs", {})[entry.entry_id] = self.rotation_epoch(entry) + 1
        await self._persist(data)
        refresh_failed = False
        if after_persist is not None:
            try:
                after_persist()
            except Exception as err:
                # The durable configuration is already committed. Do not
                # skip rotation invalidation if sensor registration fails.
                _LOGGER.error("OrbDeck API sensor refresh failed after configuration import (%s)", type(err).__name__)
                refresh_failed = True
        # Rebind valid, previously enabled intent only after the durable
        # playlist write. A stale epoch or undersized playlist cannot restart.
        # Loaded dispatchers make this decision under their own runtime lock.
        loaded = {e.entry_id for e in self.hass.config_entries.async_loaded_entries(DOMAIN)
                  if getattr(e, "runtime_data", None) is not None}
        for entry in changed:
            if entry.entry_id not in loaded and entry.options.get(CONF_ROTATION_ENABLED) is True:
                keep = (entry.options.get(CONF_ROTATION_EPOCH, 0) ==
                        previous.get("rotation_epochs", {}).get(entry.entry_id, 0)
                        and len(effective_rotation(previous, entry.entry_id)) >= 2
                        and len(effective_rotation(data, entry.entry_id)) >= 2)
                options = {**entry.options, CONF_ROTATION_ENABLED: keep}
                if keep:
                    options[CONF_ROTATION_EPOCH] = self.rotation_epoch(entry)
                self.hass.config_entries.async_update_entry(entry, options=options)
        await self._notify_devices()
        return refresh_failed

    async def save_rotation(self, rotation_id, name, steps, revision):
        async with self.lock:
            if revision != self.rotation_revision:
                raise ValueError("Configuration changed. Reload the rotation editor.")
            key, rotation = validate_definition(self.rotations, rotation_id, name, steps, self.scenes)
            data = deepcopy(self.data)
            data["rotations"][key] = rotation
            await self._publish_rotations(data)
            return key

    async def delete_rotation(self, rotation_id, revision):
        async with self.lock:
            if revision != self.rotation_revision:
                raise ValueError("Configuration changed. Reload the rotation editor.")
            if rotation_id not in self.rotations:
                raise ValueError("Rotation no longer exists.")
            if any(self.assigned_rotation(e.entry_id) == rotation_id for e in self._entries()):
                raise ValueError("Unassign or reassign all devices before deleting this rotation.")
            data = deepcopy(self.data)
            del data["rotations"][rotation_id]
            for entry_id, assigned in data["rotation_assignments"].items():
                if assigned == rotation_id:
                    data["rotation_assignments"][entry_id] = None
            await self._publish_rotations(data)

    async def assign_rotation(self, entry_id, rotation_id, revision=None):
        async with self.lock:
            if revision is not None and revision != self.rotation_revision:
                raise ValueError("Configuration changed. Reload the rotation editor.")
            if not any(e.entry_id == entry_id for e in self._entries()):
                raise ValueError("OrbDeck device no longer exists.")
            if rotation_id is not None and rotation_id not in self.rotations:
                raise ValueError("Rotation no longer exists.")
            data = deepcopy(self.data)
            data["rotation_assignments"][entry_id] = rotation_id
            await self._publish_rotations(data)


    async def _persist(self, data):
        if self._write_uncertain:
            raise HomeAssistantError("OrbDeck storage must be reloaded after an unverified write. Restart Home Assistant.")
        # HA Store logs write failures rather than raising. Read back before
        # publishing a new catalog; never remove original entry data.
        try:
            await self.store.async_save(data)
            verified = await Store(self.hass, 1, CATALOG_KEY, private=True,
                                   atomic_writes=True).async_load()
        except asyncio.CancelledError:
            self._write_uncertain = True
            raise
        except Exception as err:
            self._write_uncertain = True
            raise HomeAssistantError("OrbDeck scene catalog could not be saved") from err
        if verified != data:
            # If disk still contains the previous snapshot, a retry is safe.
            # Otherwise fail closed until HA reloads the durable snapshot.
            self._write_uncertain = verified != self.data
            raise HomeAssistantError("OrbDeck scene catalog could not be saved")
        # Keep equal source objects stable across unrelated scene/rotation
        # commits so an in-flight API poll is not spuriously invalidated.
        if "api_sources" in data:
            previous_sources = self.data.get("api_sources", {})
            data["api_sources"] = {key: previous_sources[key]
                                   if key in previous_sources and previous_sources[key] == source
                                   else source for key, source in data["api_sources"].items()}
        self.data = data

    async def initialize(self):
        stored = await self.store.async_load()
        if self._write_uncertain and stored is None:
            raise HomeAssistantError("OrbDeck storage could not be reloaded.")
        self._write_uncertain = False
        if stored is not None:
            if not isinstance(stored, dict) or not isinstance(stored.get("scenes"), dict) or not isinstance(stored.get("imports"), dict):
                raise HomeAssistantError("Invalid OrbDeck scene catalog; restore a backup")
            rotations = stored.get("rotations", {})
            assignments = stored.get("rotation_assignments", {})
            epochs = stored.get("rotation_epochs", {})
            if (not isinstance(epochs, dict)
                    or any(type(epoch) is not int or epoch < 0 for epoch in epochs.values())
                    or not isinstance(rotations, dict) or not isinstance(assignments, dict)
                    or any(not isinstance(r, dict) or not isinstance(r.get("name"), str)
                           or not isinstance(r.get("steps"), list) for r in rotations.values())
                    or any(a is not None and (not isinstance(a, str) or a not in rotations)
                           for a in assignments.values())):
                raise HomeAssistantError("Invalid OrbDeck rotation library; restore a backup")
            self.data = stored
        await self.import_entries()

    async def import_entries(self):
        async with self.lock:
            entries = self._entries()
            merged = merge_legacy_entries(self.data, [(e.entry_id, e.options) for e in entries])
            merged = migrate_rotations(merged, [(e.entry_id, e.title, e.options) for e in entries])
            if merged != self.data:
                await self._persist(merged)
                await self._notify_devices()

    async def replace(self, scenes, revision):
        async with self.lock:
            if revision != self.revision:
                raise ValueError("catalog_conflict")
            if not scenes:
                raise ValueError("last_scene")
            data = prune_deleted_scenes({**deepcopy(self.data), "scenes": deepcopy(scenes)})
            await self._publish_rotations(data)

    async def _notify_devices(self):
        for entry in self.hass.config_entries.async_loaded_entries(DOMAIN):
            dispatcher = getattr(entry, "runtime_data", None)
            if dispatcher is None:
                continue
            try:
                await dispatcher.async_replace_catalog(self.scenes, self.rotation(entry), self.rotation_epoch(entry))
            except Exception as err:
                _LOGGER.error("Could not update OrbDeck %s after catalog change (%s)",
                              entry.title, type(err).__name__)
        if self.on_change is not None:
            self.on_change()


def get_catalog(hass):
    return hass.data[CATALOG_KEY]
