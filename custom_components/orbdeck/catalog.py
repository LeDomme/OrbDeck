"""Shared HA-side scene library; old config-entry layouts remain untouched."""
import asyncio
from copy import deepcopy
import logging

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .editor_data import options_revision
from .scenes import merge_legacy_entries, map_legacy_scene, catalog_rotation_options
from .rotation import load_rotation

CATALOG_KEY = "orbdeck.scene_catalog"
_LOGGER = logging.getLogger(__name__)


class SceneCatalog:
    def __init__(self, hass):
        self.hass = hass
        self.store = Store(hass, 1, CATALOG_KEY, private=True, atomic_writes=True)
        self.data = {"scenes": {}, "imports": {}}
        self.lock = asyncio.Lock()
        self.on_change = None

    @property
    def scenes(self):
        return deepcopy(self.data["scenes"])

    @property
    def revision(self):
        return options_revision({"scenes": self.data["scenes"]})

    def legacy_id(self, entry_id, scene_id):
        return map_legacy_scene(self.data, entry_id, scene_id)

    def rotation(self, entry):
        return load_rotation(
            catalog_rotation_options(self.data, entry.entry_id, entry.options),
            self.data["scenes"],
        )

    async def _persist(self, data):
        await self.store.async_save(data)
        # HA Store logs write failures rather than raising. Read back before
        # publishing a new catalog; never remove original entry data.
        verified = await Store(self.hass, 1, CATALOG_KEY, private=True,
                               atomic_writes=True).async_load()
        if verified != data:
            raise HomeAssistantError("OrbDeck scene catalog could not be saved")
        self.data = data

    async def initialize(self):
        stored = await self.store.async_load()
        if stored is not None:
            if not isinstance(stored, dict) or not isinstance(stored.get("scenes"), dict) or not isinstance(stored.get("imports"), dict):
                raise HomeAssistantError("Invalid OrbDeck scene catalog; restore a backup")
            self.data = stored
        await self.import_entries()

    async def import_entries(self):
        async with self.lock:
            entries = [(e.entry_id, e.options)
                       for e in self.hass.config_entries.async_entries(DOMAIN)]
            merged = merge_legacy_entries(self.data, entries)
            if merged != self.data:
                await self._persist(merged)
                await self._notify_devices()

    async def replace(self, scenes, revision):
        async with self.lock:
            if revision != self.revision:
                raise ValueError("catalog_conflict")
            if not scenes:
                raise ValueError("last_scene")
            data = {**self.data, "scenes": deepcopy(scenes)}
            if data != self.data:
                await self._persist(data)
                await self._notify_devices()

    async def _notify_devices(self):
        for entry in self.hass.config_entries.async_loaded_entries(DOMAIN):
            dispatcher = getattr(entry, "runtime_data", None)
            if dispatcher is None:
                continue
            try:
                await dispatcher.async_replace_catalog(self.scenes, self.rotation(entry))
            except Exception:
                _LOGGER.exception("Could not update OrbDeck %s after catalog change", entry.title)
        if self.on_change is not None:
            self.on_change()


def get_catalog(hass):
    return hass.data[CATALOG_KEY]
