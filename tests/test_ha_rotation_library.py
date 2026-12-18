"""Shared rotation migration, persistence and device assignment regressions."""
import importlib
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

PACKAGE = "orbdeck_rotation_library_test"
pkg = types.ModuleType(PACKAGE)
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/orbdeck")]
sys.modules[PACKAGE] = pkg
lib = importlib.import_module(PACKAGE + ".rotation_library")
scenes = importlib.import_module(PACKAGE + ".scenes")


def playlist(scene_id="default", duration=20):
    return [{"scene_id": "__clock__", "duration": 5},
            {"scene_id": scene_id, "duration": duration}]


class MigrationTest(unittest.TestCase):
    def test_migration_remaps_deduplicates_and_is_idempotent(self):
        old = {"scenes": {"old": {"name": "Office", "slots": {}}},
               "rotation": playlist("old"), "rotation_enabled": True}
        second = {"scenes": {"different": {"name": "Office", "slots": {}}},
                  "rotation": playlist("different")}
        entries = [("a", "Office", old), ("b", "Second", second),
                   ("empty", "Empty", {}), ("bad", "Bad", {"rotation": [{"scene_id": "__clock__", "duration": 0}]})]
        base = scenes.merge_legacy_entries({}, [(key, options) for key, _, options in entries])
        original = deepcopy(entries)
        data = lib.migrate_rotations(base, entries)
        self.assertEqual(len(data["rotations"]), 1)
        key = data["rotation_assignments"]["a"]
        self.assertEqual(data["rotation_assignments"]["b"], key)
        self.assertIsNone(data["rotation_assignments"]["empty"])
        self.assertIsNone(data["rotation_assignments"]["bad"])
        self.assertEqual(lib.effective_rotation(data, "a"), playlist("old"))
        self.assertEqual(entries, original)
        self.assertEqual(lib.migrate_rotations(data, entries), data)
        data["rotation_assignments"]["a"] = None
        self.assertEqual(lib.migrate_rotations(data, entries), data)

    def test_colliding_legacy_scene_ids_keep_device_specific_playlists(self):
        first = {"scenes": {"default": {"name": "Office", "slots": {"1": {"label": "FIRST"}}}},
                 "rotation": playlist()}
        second = {"scenes": {"default": {"name": "Office", "slots": {"1": {"label": "SECOND"}}}},
                  "rotation": playlist()}
        entries = [("a", "First", first), ("b", "Second", second)]
        original = deepcopy(entries)
        base = scenes.merge_legacy_entries({}, [(key, options) for key, _, options in entries])
        data = lib.migrate_rotations(base, entries)
        a_id = scenes.map_legacy_scene(data, "a", "default")
        b_id = scenes.map_legacy_scene(data, "b", "default")
        self.assertNotEqual(a_id, b_id)
        self.assertEqual(data["scenes"][a_id]["slots"], first["scenes"]["default"]["slots"])
        self.assertEqual(data["scenes"][b_id]["slots"], second["scenes"]["default"]["slots"])
        self.assertNotEqual(data["scenes"][a_id]["name"], data["scenes"][b_id]["name"])
        self.assertEqual(lib.effective_rotation(data, "a"), playlist(a_id))
        self.assertEqual(lib.effective_rotation(data, "b"), playlist(b_id))
        del data["scenes"][b_id]
        lib.prune_deleted_scenes(data)
        reloaded = scenes.merge_legacy_entries(data, [(key, options) for key, _, options in entries])
        self.assertEqual(lib.migrate_rotations(reloaded, entries), data)
        self.assertNotIn(b_id, reloaded["scenes"])
        self.assertEqual(entries, original)

    def test_existing_catalog_ids_and_deleted_scenes(self):
        base = {"scenes": {"default": {"name": "Default", "slots": {}}},
                "imports": {"a": {"legacy": "default"}}}
        data = lib.migrate_rotations(base, [("a", "Device", {"catalog_rotation": True,
            "rotation": playlist("default")})])
        self.assertEqual(lib.effective_rotation(data, "a"), playlist())
        data["scenes"] = {"other": {"name": "Other", "slots": {}}}
        lib.prune_deleted_scenes(data)
        self.assertEqual(lib.effective_rotation(data, "a"), [{"scene_id": "__clock__", "duration": 5}])

    def test_names_validation_and_copy(self):
        catalog = {"default": {}}
        key, rotation = lib.validate_definition({}, None, " Office ", playlist(), catalog)
        self.assertEqual(rotation["name"], "Office")
        for name in ("", "x"*41, "office", "NO ROTATION"):
            with self.assertRaises(ValueError):
                lib.validate_definition({key: rotation}, None, name, [], catalog)
        self.assertEqual(lib.validate_definition({key: rotation}, key, "Renamed", [], catalog)[0], key)
        other, _ = lib.validate_definition({key: rotation}, None, "Copy", playlist(), catalog)
        self.assertNotEqual(other, key)
        for steps in (playlist("missing"), playlist(duration=4), playlist(duration=5.5), playlist()*21):
            with self.assertRaises(ValueError):
                lib.validate_definition({}, None, "Test", steps, catalog)


class CatalogTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.persisted = None
        owner = self
        class Store:
            def __init__(self, *args, **kwargs):
                pass
            async def async_save(self, data):
                owner.persisted = deepcopy(data)
            async def async_load(self):
                return deepcopy(owner.persisted)
        def revision(data):
            return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
        modules = {
            "homeassistant": types.ModuleType("homeassistant"),
            "homeassistant.exceptions": types.SimpleNamespace(HomeAssistantError=type("HomeAssistantError", (Exception,), {})),
            "homeassistant.helpers": types.ModuleType("homeassistant.helpers"),
            "homeassistant.helpers.storage": types.SimpleNamespace(Store=Store),
            PACKAGE+".editor_data": types.SimpleNamespace(options_revision=revision),
        }
        ctx = patch.dict(sys.modules, modules)
        ctx.start()
        self.addCleanup(ctx.stop)
        self.mod = importlib.import_module(PACKAGE+".catalog")
        self.addCleanup(sys.modules.pop, PACKAGE+".catalog", None)
        self.a = types.SimpleNamespace(entry_id="a", title="Office", options={"rotation": playlist(), "rotation_enabled": True}, runtime_data=types.SimpleNamespace(async_replace_catalog=AsyncMock()))
        self.b = types.SimpleNamespace(entry_id="b", title="Second", options={"rotation": playlist(), "rotation_enabled": True})
        self.c = types.SimpleNamespace(entry_id="c", title="Other", options={"rotation": playlist(duration=30)})
        self.entries = [self.a, self.b, self.c]
        def update(entry, *, options):
            entry.options = options
        self.hass = types.SimpleNamespace(config_entries=types.SimpleNamespace(
            async_entries=lambda domain: self.entries,
            async_loaded_entries=lambda domain: [self.a],
            async_update_entry=Mock(side_effect=update)))
        self.catalog = self.mod.SceneCatalog(self.hass)

    async def test_persistence_shared_assignments_and_revision(self):
        c = self.catalog
        await c.initialize()
        key = c.assigned_rotation("a")
        self.assertEqual(c.assigned_rotation("b"), key)
        self.assertNotEqual(c.assigned_rotation("c"), key)
        self.assertTrue(self.a.options["rotation_enabled"])
        self.assertTrue(self.b.options["rotation_enabled"])
        stale = c.rotation_revision
        await c.save_rotation(key, "Renamed", playlist(), stale)
        self.assertEqual(c.rotation_name("b"), "Renamed")
        self.assertTrue(self.b.options["rotation_enabled"])
        self.assertEqual(c.rotation_epoch(self.a), 0)
        self.assertEqual(c.rotation_epoch(self.b), 0)
        with self.assertRaises(ValueError):
            await c.save_rotation(key, "Stale", playlist(), stale)
        with self.assertRaisesRegex(ValueError, "Unassign"):
            await c.delete_rotation(key, c.rotation_revision)
        await c.save_rotation(key, "Renamed", playlist(duration=45), c.rotation_revision)
        self.assertEqual(c.rotation(self.a), playlist(duration=45))
        self.assertEqual(c.rotation(self.b), playlist(duration=45))
        self.assertTrue(self.b.options["rotation_enabled"])
        self.assertEqual(self.b.options["rotation_epoch"], 1)
        self.assertEqual(c.rotation(self.c), playlist(duration=30))
        self.assertEqual(c.rotation_epoch(self.a), 1)
        self.assertEqual(c.rotation_epoch(self.b), 1)
        self.assertEqual(c.rotation_epoch(self.c), 0)
        self.a.runtime_data.async_replace_catalog.assert_awaited_with(c.scenes, playlist(duration=45), 1)
        await c.assign_rotation("a", None, c.rotation_revision)
        await c.assign_rotation("b", None, c.rotation_revision)
        await c.delete_rotation(key, c.rotation_revision)
        restarted = self.mod.SceneCatalog(self.hass)
        await restarted.initialize()
        self.assertEqual(restarted.data, c.data)
        self.assertIsNone(restarted.assigned_rotation("a"))
        self.assertEqual(self.a.options["rotation"], playlist())  # archived data retained

    async def test_condition_edit_invalidates_only_effective_assigned_playlists(self):
        c = self.catalog
        await c.initialize()
        key = c.assigned_rotation("a")
        revision = c.rotation_revision
        steps = playlist()
        steps[1]["condition"] = {"entity_id": "binary_sensor.printing", "operator": "eq", "value": "on"}
        await c.save_rotation(key, "Conditional", steps, revision)
        self.assertEqual(c.rotation(self.a), steps)
        self.assertEqual(c.rotation(self.b), steps)
        self.assertEqual(c.rotation(self.c), playlist(duration=30))
        self.assertEqual([c.rotation_epoch(e) for e in self.entries], [1, 1, 0])
        self.assertTrue(self.b.options["rotation_enabled"])
        self.assertEqual(self.b.options["rotation_epoch"], 1)
        self.a.runtime_data.async_replace_catalog.assert_awaited_with(c.scenes, steps, 1)
        restarted = self.mod.SceneCatalog(self.hass)
        await restarted.initialize()
        self.assertEqual(restarted.rotation(self.a), steps)
        with self.assertRaises(ValueError):
            await restarted.save_rotation(key, "Stale", playlist(), revision)
        await restarted.save_rotation(key, "Rename only", steps, restarted.rotation_revision)
        self.assertEqual(restarted.rotation_epoch(self.a), 1)
        # Reverting the condition must increment the epoch too.
        await restarted.save_rotation(key, "Rename only", playlist(), restarted.rotation_revision)
        self.assertEqual([restarted.rotation_epoch(e) for e in self.entries], [2, 2, 0])

    async def test_interrupted_playlist_save_persists_invalidation_before_options(self):
        c = self.catalog
        await c.initialize()
        key = c.assigned_rotation("a")
        original_options = [deepcopy(entry.options) for entry in self.entries]
        persist = c._persist

        async def interrupted(data):
            await persist(data)
            raise RuntimeError("Simulated interruption after catalog commit")

        with patch.object(c, "_persist", side_effect=interrupted):
            with self.assertRaisesRegex(RuntimeError, "Simulated interruption"):
                await c.save_rotation(key, "Office", playlist(duration=45), c.rotation_revision)
        self.assertEqual([entry.options for entry in self.entries], original_options)
        restarted = self.mod.SceneCatalog(self.hass)
        await restarted.initialize()
        self.assertEqual(restarted.rotation(self.a), playlist(duration=45))
        self.assertEqual(restarted.rotation_epoch(self.a), 1)
        self.assertEqual(restarted.rotation_epoch(self.b), 1)
        self.assertEqual(restarted.rotation_epoch(self.c), 0)
        # Reverting the playlist must not resurrect the old enable intent.
        await restarted.save_rotation(key, "Office", playlist(), restarted.rotation_revision)
        self.assertEqual(restarted.rotation_epoch(self.a), 2)
        self.assertEqual(restarted.rotation_epoch(self.b), 2)
        self.assertFalse(self.b.options["rotation_enabled"])

    async def test_unloaded_disabled_entry_stays_disabled_on_edit(self):
        c = self.catalog
        await c.initialize()
        self.b.options["rotation_enabled"] = False
        await c.save_rotation(c.assigned_rotation("b"), "Changed", playlist(duration=45), c.rotation_revision)
        self.assertFalse(self.b.options["rotation_enabled"])
        self.assertEqual(c.rotation_epoch(self.b), 1)
        self.assertNotIn("rotation_epoch", self.b.options)

    async def test_failed_playlist_write_does_not_invalidate_intent(self):
        c = self.catalog
        await c.initialize()
        original = deepcopy(c.data)
        entry_options = [deepcopy(entry.options) for entry in self.entries]
        with patch.object(c.store, "async_save", AsyncMock(return_value=None)):
            with self.assertRaisesRegex(Exception, "could not be saved"):
                await c.save_rotation(c.assigned_rotation("a"), "Office", playlist(duration=45), c.rotation_revision)
        self.assertEqual(c.data, original)
        self.assertEqual(self.persisted, original)
        self.assertEqual([entry.options for entry in self.entries], entry_options)
        self.assertEqual(c.rotation_epoch(self.a), 0)

    async def test_scene_delete_prunes_and_rejects_stale_save(self):
        c = self.catalog
        await c.initialize()
        key = c.assigned_rotation("a")
        revision = c.rotation_revision
        await c.replace({"new": {"name": "New", "slots": {}}}, c.revision)
        self.assertEqual(c.rotations[key]["steps"], [{"scene_id": "__clock__", "duration": 5}])
        self.assertFalse(self.b.options["rotation_enabled"])
        with self.assertRaises(ValueError):
            await c.save_rotation(key, "Stale", playlist(), revision)


    async def test_failed_migration_write_preserves_old_catalog_and_entry_options(self):
        self.persisted = {
            "scenes": {"default": {"name": "Default", "slots": {}}},
            "imports": {key: {} for key in ("a", "b", "c")},
        }
        original = deepcopy(self.persisted)
        entry_options = [deepcopy(entry.options) for entry in self.entries]
        c = self.catalog
        # Simulate HA Store logging a write error without raising.
        with patch.object(c.store, "async_save", AsyncMock(return_value=None)):
            with self.assertRaisesRegex(Exception, "could not be saved"):
                await c.initialize()
        self.assertEqual(c.data, original)
        self.assertEqual(self.persisted, original)
        self.assertEqual([entry.options for entry in self.entries], entry_options)
        self.a.runtime_data.async_replace_catalog.assert_not_awaited()
        # The next initialization may retry without altering legacy data.
        await c.initialize()
        self.assertEqual(c.rotation(self.a), playlist())
        self.assertEqual([entry.options for entry in self.entries], entry_options)
        self.assertEqual(c.data, self.persisted)
