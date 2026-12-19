"""Portable configuration, atomic shared-store migration and merge regressions."""

import asyncio
from copy import deepcopy
import importlib
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

PACKAGE = "orbdeck_bundle_test"
pkg = types.ModuleType(PACKAGE)
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/orbdeck")]
sys.modules[PACKAGE] = pkg
bundles = importlib.import_module(PACKAGE + ".config_bundle")
options = importlib.import_module(PACKAGE + ".options")
source_data = importlib.import_module(PACKAGE + ".source_data")
S = "a" * 32
F = "b" * 32
API_ENTITY = "sensor.custom_api"
DEVICES = {"one": "OrbDeck Office", "two": "OrbDeck Bedroom"}


def fixture(protected=True):
    source = {
        "id": S, "name": "Weather API", "url": "https://example.com/data",
        "format": "json", "interval": 300,
        "headers": {"X-Example": "fixture-value"} if protected else {},
        "fields": [{"id": F, "name": "Temperature", "type": "number", "path": "value", "unit": "C"}],
    }
    one = options.normalize_slot({"kind": "sensor", "entity_id": API_ENTITY,
                                  "label": "API", "icon": "temperature"})[0]
    two = options.normalize_slot({"kind": "calendar", "entity_id": "calendar.office"})[0]
    three = options.normalize_slot({"kind": "text", "label": "Welcome"})[0]
    # The temperature symbol is a stable ID from the source repository.
    assert one is not None and two is not None and three is not None
    return {"scenes": {"default": {"name": "Office", "slots": {"1": one, "2": two, "3": three}}},
            "rotations": {"rotation": {"name": "Every day", "steps": [
                {"scene_id": "__clock__", "duration": 30}, {"scene_id": "default", "duration": 60}]}},
            "rotation_assignments": {"one": "rotation", "two": None},
            "imports": {"one": {"legacy": "default"}},
            "rotation_epochs": {"one": 5}, "api_sources": {S: source}, "api_entity_ids": {}}


def empty():
    return {"scenes": {"default": {"name": "Default", "slots": {}}},
            "rotations": {}, "rotation_assignments": {"new": None}, "imports": {},
            "api_sources": {}, "api_entity_ids": {}}


def portable(data=None):
    data = fixture() if data is None else data
    return bundles.export_bundle(data, DEVICES, {F: API_ENTITY})


def plan(document, current, *, devices=None, entity_ids=None, occupied=(), lookup=lambda _: None,
         entities=None, assignments=None, revision="r1"):
    return bundles.plan_import(document, current, devices or {}, entity_ids or {},
                               set(occupied), lookup, entities or {}, assignments or {}, revision)


class BundleTest(unittest.TestCase):
    def test_mdi_v6_roundtrip_preserves_names_and_rejects_older_versions(self):
        current = fixture()
        form = {"kind": "sensor", "entity_id": "sensor.test", "icon": "mdi:thermometer"}
        current["scenes"]["default"]["slots"]["3"] = options.normalize_slot(form)[0]
        doc = portable(current)
        self.assertEqual(doc["version"], 6)
        self.assertEqual(bundles.parse_bundle(json.dumps(doc)), doc)
        self.assertEqual(doc["scenes"]["default"]["slots"]["3"]["icon"], "mdi:thermometer")
        for version in (1, 2, 3, 4, 5):
            with self.assertRaisesRegex(ValueError, "MDI icons require"):
                bundles.parse_bundle(json.dumps({**doc, "version": version}))
        bad = deepcopy(doc)
        bad["scenes"]["default"]["slots"]["3"]["icon"] = "mdi:unverified"
        with self.assertRaises(ValueError):
            bundles.parse_bundle(json.dumps(bad))
        bad["scenes"]["default"]["slots"]["3"]["icon"] = "mdi:thermometer"
        bad["scenes"]["default"]["slots"]["3"]["samples"] = [0]*72
        with self.assertRaises(ValueError):
            bundles.parse_bundle(json.dumps(bad))
        current["scenes"]["default"]["slots"]["3"] = options.normalize_slot({**form, "icon": "power"})[0]
        self.assertEqual(portable(current)["version"], 1)

    def test_formatted_text_v5_and_legacy_portability(self):
        current = fixture()
        form = {"kind": "text", "label": "HELLO", "text_alignment": "left",
                "text_size": "small", "text_max_lines": "1"}
        current["scenes"]["default"]["slots"]["3"] = options.normalize_slot(form)[0]
        doc = portable(current)
        self.assertEqual(doc["version"], 5)
        self.assertEqual(bundles.parse_bundle(json.dumps(doc)), doc)
        for version in (1, 2, 3, 4):
            with self.assertRaisesRegex(ValueError, "Formatted text requires"):
                bundles.parse_bundle(json.dumps({**doc, "version": version}))
        bad = deepcopy(doc)
        bad["scenes"]["default"]["slots"]["3"]["text_size"] = "invalid"
        with self.assertRaises(ValueError):
            bundles.parse_bundle(json.dumps(bad))
        current["scenes"]["default"]["slots"]["3"] = options.normalize_slot({"kind":"text","label":"HELLO"})[0]
        self.assertEqual(portable(current)["version"], 1)

    def test_countdown_v4_roundtrip_and_remap(self):
        current = fixture()
        slots = current["scenes"]["default"]["slots"]
        for i, cfg in enumerate([
            {"countdown_source": "timer", "entity_id": "timer.kitchen"},
            {"countdown_source": "timestamp", "entity_id": "sensor.next"},
            {"countdown_source": "duration", "entity_id": API_ENTITY, "countdown_unit": "minutes"},
            {"countdown_source": "target", "countdown_target": "2027-01-01T00:00:00Z"},
        ], 1):
            slots[str(i)] = options.normalize_slot({"kind": "countdown", **cfg})[0]
        current["rotations"]["rotation"]["steps"][0]["condition"] = {
            "entity_id": "sensor.next", "operator": "gt", "value": 2}
        doc = portable(current)
        self.assertEqual(doc["version"], 4)
        self.assertEqual(bundles.parse_bundle(json.dumps(doc)), doc)
        for version in (1, 2, 3):
            with self.assertRaises(ValueError):
                bundles.parse_bundle(json.dumps({**doc, "version": version}))
        result, preview = plan(doc, empty(), entities={"timer.kitchen": "timer.office", "sensor.next": "sensor.target"})
        target = next(scene for key, scene in result["scenes"].items() if key != "default")["slots"]
        self.assertEqual(target["1"]["entity_id"], "timer.office")
        self.assertEqual(target["2"]["entity_id"], "sensor.target")
        self.assertEqual(target["3"]["entity_id"], result["api_entity_ids"][F])
        self.assertEqual(target["4"]["entity_id"], "")
        self.assertEqual(target["4"]["countdown_target"], "2027-01-01T00:00:00Z")
        self.assertEqual({r["from"] for r in preview["entities"]}, {"timer.kitchen", "sensor.next", API_ENTITY})
        with self.assertRaises(ValueError):
            plan(doc, empty(), entities={"timer.kitchen": "sensor.wrong"})
        self.assertEqual(bundles.export_bundle(result, {}, result["api_entity_ids"])["version"], 4)

    def test_roundtrip_existing_configuration_no_changes_or_secrets(self):
        current = fixture()
        original = deepcopy(current)
        doc = portable(current)
        raw = json.dumps(doc)
        for excluded in ("fixture-value", "X-Example", '"headers"', "rotation_epochs", '"imports"'):
            self.assertNotIn(excluded, raw)
        self.assertTrue(doc["sources"][0]["requires_headers"])
        self.assertEqual(bundles.parse_bundle(raw), doc)
        merged, preview = plan(doc, current, devices=DEVICES, entity_ids={F: API_ENTITY},
                               occupied=(API_ENTITY, "calendar.office"))
        self.assertEqual(merged, original)
        self.assertEqual(current, original)
        self.assertTrue(all(row["action"] == "reuse" for key in ("scenes", "rotations", "sources")
                            for row in preview[key]))
        self.assertFalse(preview["sources"][0]["requires_headers"])
        self.assertFalse(any(row["changes"] for row in preview["devices"]))

    def test_isolated_restore_collision_and_reference_remap(self):
        original = empty()
        doc = portable()
        kwargs = dict(devices={"new": "New HA"}, assignments={"one": "new", "two": None},
                      entities={"calendar.office": "calendar.home"}, occupied=("calendar.home",))
        result, preview = plan(doc, original, **kwargs)
        self.assertEqual(original, empty())
        self.assertEqual(result["scenes"]["default"], original["scenes"]["default"])
        target = next(key for key in result["scenes"] if key != "default")
        self.assertEqual(result["rotations"]["rotation"]["steps"][1]["scene_id"], target)
        self.assertEqual(result["rotation_assignments"]["new"], "rotation")
        self.assertEqual(result["scenes"][target]["slots"]["2"]["entity_id"], "calendar.home")
        field = result["api_sources"][S]["fields"][0]
        self.assertEqual(field["id"], F)
        self.assertEqual(result["scenes"][target]["slots"]["1"]["entity_id"], result["api_entity_ids"][F])
        self.assertTrue(result["api_sources"][S]["needs_headers"])
        self.assertEqual(result["api_sources"][S]["headers"], {})
        self.assertEqual(plan(doc, original, **kwargs), (result, preview))
        # Verify the merged configuration is also exportable and portable.
        exported = bundles.export_bundle(result, {"new": "New HA"}, result["api_entity_ids"])
        self.assertEqual(bundles.parse_bundle(json.dumps(exported)), exported)
        _, changed = plan(doc, original, **{**kwargs, "revision": "r2"})
        self.assertNotEqual(changed["token"], preview["token"])

    def test_colliding_source_and_field_ids_never_reuse_credentials(self):
        current = fixture()
        doc = portable()
        doc["sources"][0]["url"] = "https://other.example.com/data"
        merged, preview = plan(doc, current, devices=DEVICES, entity_ids={F: API_ENTITY},
                               occupied=(API_ENTITY, "sensor.orbdeck_api_" + F))
        self.assertEqual(current["api_sources"][S], merged["api_sources"][S])
        source = next(value for key, value in merged["api_sources"].items() if key != S)
        self.assertNotEqual(source["fields"][0]["id"], F)
        self.assertEqual(source["name"], "Weather API (2)")
        self.assertEqual(source["headers"], {})
        self.assertTrue(source["needs_headers"])
        self.assertEqual(len(merged["rotations"]), 2)
        self.assertTrue(preview["devices"][0]["changes"])
        self.assertEqual(merged["rotation_assignments"]["one"],
                         next(key for key in merged["rotations"] if key != "rotation"))

    def test_entity_registry_collision_even_without_source(self):
        doc = portable()
        result, preview = plan(doc, empty(), lookup=lambda key: "sensor.orphan" if key == F else None)
        new_field = result["api_sources"][S]["fields"][0]["id"]
        self.assertNotEqual(new_field, F)
        self.assertIn("sensor.orbdeck_api_" + new_field, [row["to"] for row in preview["entities"]])
        result, _ = plan(doc, empty(), occupied=("sensor.orbdeck_api_" + F,))
        self.assertNotEqual(result["api_sources"][S]["fields"][0]["id"], F)

    def test_v2_condition_roundtrip_and_external_and_automatic_api_remapping(self):
        current = fixture()
        self.assertEqual(portable(current)["version"], 1)
        # Entity references may exist solely in a rotation, not in any widget.
        del current["scenes"]["default"]["slots"]["1"]
        steps = current["rotations"]["rotation"]["steps"]
        steps[0]["condition"] = {"entity_id": "binary_sensor.printing", "operator": "eq", "value": "on"}
        steps[1]["condition"] = {"entity_id": API_ENTITY, "operator": "gte", "value": 20.5}
        original = deepcopy(current)
        doc = portable(current)
        self.assertEqual(doc["version"], 2)
        parsed = bundles.parse_bundle(json.dumps(doc))
        self.assertEqual(parsed, doc)
        merged, preview = plan(parsed, current, devices=DEVICES, entity_ids={F: API_ENTITY},
                               occupied=(API_ENTITY, "binary_sensor.printing", "calendar.office"))
        self.assertEqual(current, original)
        self.assertEqual(merged, original)
        self.assertEqual(preview["rotations"][0]["action"], "reuse")
        rows = {r["from"]: r for r in preview["entities"]}
        self.assertFalse(rows["binary_sensor.printing"]["automatic"])
        self.assertTrue(rows[API_ENTITY]["automatic"])
        merged, preview = plan(parsed, empty(), devices={"new": "New HA"},
                               assignments={"one": "new", "two": None},
                               entities={"binary_sensor.printing": "binary_sensor.other"},
                               occupied=("binary_sensor.other", "calendar.office"))
        steps = merged["rotations"]["rotation"]["steps"]
        self.assertEqual(steps[0]["condition"], {"entity_id": "binary_sensor.other", "operator": "eq", "value": "on"})
        self.assertEqual(steps[1]["condition"], {"entity_id": merged["api_entity_ids"][F], "operator": "gte", "value": 20.5})
        self.assertNotEqual(steps[1]["scene_id"], "default")
        self.assertEqual(merged["rotation_assignments"]["new"], "rotation")
        exported = bundles.export_bundle(merged, {"new": "New HA"}, merged["api_entity_ids"])
        self.assertEqual(bundles.parse_bundle(json.dumps(exported)), exported)
        with self.assertRaisesRegex(ValueError, "Unknown or automatic"):
            plan(parsed, empty(), entities={API_ENTITY: "sensor.other"})

    def test_v3_range_attributes_and_threshold_entity_remapping(self):
        current = fixture()
        del current["scenes"]["default"]["slots"]["1"]
        c = {"entity_id": "climate.office", "operator": "range", "attribute": "current_temperature",
             "above": {"entity_id": API_ENTITY, "inclusive": True},
             "below": {"entity_id": "input_number.limit", "inclusive": False}}
        current["rotations"]["rotation"]["steps"][0]["condition"] = c
        doc = portable(current)
        self.assertEqual(doc["version"], 3)
        parsed = bundles.parse_bundle(json.dumps(doc))
        results, preview = plan(parsed, current, devices=DEVICES, entity_ids={F: API_ENTITY},
                                occupied=(API_ENTITY, "climate.office", "input_number.limit"))
        self.assertEqual(results, current)
        self.assertEqual(preview["rotations"][0]["action"], "reuse")
        rows = {r["from"]: r for r in preview["entities"]}
        self.assertTrue(rows[API_ENTITY]["automatic"])
        self.assertIn("input_number.limit", rows)
        merged, _ = plan(parsed, empty(), entities={"climate.office": "climate.new",
                                                     "input_number.limit": "input_number.new_limit"})
        mapped = merged["rotations"]["rotation"]["steps"][0]["condition"]
        self.assertEqual(mapped, {**c, "entity_id": "climate.new",
                                  "above": {"entity_id": merged["api_entity_ids"][F], "inclusive": True},
                                  "below": {"entity_id": "input_number.new_limit", "inclusive": False}})
        exported = bundles.export_bundle(merged, {"new": "New HA"}, merged["api_entity_ids"])
        self.assertEqual(bundles.parse_bundle(json.dumps(exported)), exported)
        for version in (1, 2):
            with self.assertRaises(ValueError):
                bundles.parse_bundle(json.dumps({**doc, "version": version}))
        # An attribute-only state condition also needs version 3.
        current["rotations"]["rotation"]["steps"][0]["condition"] = {
            "entity_id": "climate.office", "operator": "eq", "value": "eco", "attribute": "preset_mode"}
        self.assertEqual(portable(current)["version"], 3)

    def test_version_1_rejects_conditions_and_v2_rejects_invalid_fields(self):
        doc = portable()
        legacy = deepcopy(doc)
        condition = {"entity_id": "sensor.power", "operator": "gt", "value": 20}
        doc["rotations"]["rotation"]["steps"][0]["condition"] = condition
        with self.assertRaisesRegex(ValueError, "Invalid rotation steps"):
            bundles.parse_bundle(json.dumps(doc))
        doc["version"] = 2
        self.assertEqual(bundles.parse_bundle(json.dumps(doc)), doc)
        for bad in (None, {}, {**condition, "extra": "x"}, {**condition, "operator": "template"},
                    {**condition, "value": "20"}, {**condition, "value": True},
                    {**condition, "entity_id": "not-an-entity"}):
            edited = deepcopy(doc)
            edited["rotations"]["rotation"]["steps"][0]["condition"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                bundles.parse_bundle(json.dumps(edited))
        self.assertEqual(bundles.parse_bundle(json.dumps(legacy)), legacy)

    def test_strict_validation_rejects_malformed_documents(self):
        good = portable()
        for raw in ("{", "[]", " " * (bundles.MAX_BYTES + 1), '{"version":1,"version":1}',
                    json.dumps({**good, "version": True}), json.dumps({**good, "version": 7}),
                    json.dumps({**good, "unexpected": True})):
            with self.subTest(raw=raw[:30]), self.assertRaises(ValueError):
                bundles.parse_bundle(raw)
        def invalid(change):
            doc = deepcopy(good)
            change(doc)
            with self.assertRaises(ValueError):
                bundles.parse_bundle(json.dumps(doc))
        invalid(lambda d: d["scenes"]["default"]["slots"]["1"].update(extra="x"))
        invalid(lambda d: d["scenes"]["default"]["slots"]["1"].update(minimum=float("inf")))
        invalid(lambda d: d["scenes"]["default"]["slots"]["1"].update(kind="span_graph"))
        invalid(lambda d: d["rotations"]["rotation"]["steps"][1].update(scene_id="missing"))
        invalid(lambda d: d["rotations"]["rotation"]["steps"][1].update(duration=True))
        invalid(lambda d: d["sources"][0].update(headers={"X-Example": "unused"}))
        invalid(lambda d: d["sources"][0].update(url="https://127.0.0.1/"))
        invalid(lambda d: d["sources"][0]["fields"].append(deepcopy(d["sources"][0]["fields"][0])))
        invalid(lambda d: d["devices"][0].update(rotation_id="missing"))

    def test_portable_bundle_rejects_malformed_unicode(self):
        doc = portable()
        doc["scenes"]["default"]["name"] = "Grüße ☀"
        self.assertEqual(bundles.parse_bundle(json.dumps(doc))["scenes"]["default"]["name"], "Grüße ☀")
        for change in (
            lambda d: d["scenes"]["default"].update(name=chr(0xd800)),
            lambda d: d["sources"][0]["fields"][0].update(name=chr(0xdfff)),
            lambda d: d["rotations"]["rotation"].update(name=chr(0xd800)),
            lambda d: d["devices"][0].update(title=chr(0xdfff)),
        ):
            edited = deepcopy(doc)
            change(edited)
            with self.assertRaisesRegex(ValueError, "Invalid configuration structure"):
                bundles.parse_bundle(json.dumps(edited))

    def test_invalid_mappings_and_capacity_preserve_original(self):
        doc = portable()
        for kwargs in ({"entities": {API_ENTITY: "sensor.other"}},
                       {"entities": {"calendar.office": "not-an-entity"}},
                       {"entities": {"calendar.office": "sensor.wrong_domain"}},
                       {"assignments": {"one": "new", "two": "new"}},
                       {"assignments": {"one": "not-installed"}}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                plan(doc, empty(), devices={"new": "Test"}, **kwargs)
        current = empty()
        current["scenes"] = {str(i): {"name": str(i), "slots": {}} for i in range(100)}
        before = deepcopy(current)
        with self.assertRaisesRegex(ValueError, "library is full"):
            plan(doc, current)
        self.assertEqual(current, before)


class PersistenceTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        persisted = self.persisted = {}
        owner = self
        class Store:
            def __init__(self, _hass, _version, key, **kwargs):
                self.key = key
            async def async_save(self, data):
                persisted[self.key] = deepcopy(data)
            async def async_load(self):
                if owner.read_failure:
                    return None
                return deepcopy(persisted.get(self.key))
        self.read_failure = False
        registry = types.SimpleNamespace(async_get_entity_id=Mock(return_value=None), entities={})
        registry_module = types.SimpleNamespace(async_get=lambda _: registry)
        self.http = AsyncMock(return_value=({"value": 1}, None))
        exceptions = types.SimpleNamespace(HomeAssistantError=type("HomeAssistantError", (Exception,), {}))
        self.entry = types.SimpleNamespace(entry_id="new", title="New HA",
                                           options={"rotation_enabled": True})
        config_entries = types.SimpleNamespace(async_entries=lambda _: [self.entry],
            async_loaded_entries=lambda _: [], async_update_entry=lambda e, options: setattr(e, "options", options))
        self.hass = types.SimpleNamespace(config_entries=config_entries,
            bus=types.SimpleNamespace(async_listen_once=Mock()), data={},
            states=types.SimpleNamespace(async_entity_ids=lambda: []))
        api = types.SimpleNamespace(websocket_command=lambda _: lambda f: f,
            require_admin=lambda f: f, async_response=lambda f: f)
        vol = types.SimpleNamespace(Required=lambda x: x, Optional=lambda x: x,
                                    All=lambda *a: a, Length=lambda **kw: kw)
        modules = {
            "homeassistant": types.ModuleType("homeassistant"),
            "homeassistant.const": types.SimpleNamespace(EVENT_HOMEASSISTANT_STOP="stop"),
            "homeassistant.exceptions": exceptions,
            "homeassistant.helpers": types.SimpleNamespace(entity_registry=registry_module),
            "homeassistant.helpers.entity_registry": registry_module,
            "homeassistant.helpers.storage": types.SimpleNamespace(Store=Store),
            "homeassistant.helpers.event": types.SimpleNamespace(async_track_time_interval=lambda *args: lambda: None),
            "homeassistant.components": types.SimpleNamespace(websocket_api=api),
            "homeassistant.core": types.SimpleNamespace(callback=lambda f: f),
            "probatio": vol,
            PACKAGE+".source_http": types.SimpleNamespace(fetch_document=self.http),
        }
        ctx = patch.dict(sys.modules, modules)
        ctx.start()
        self.addCleanup(ctx.stop)
        self.catalog_mod = importlib.import_module(PACKAGE+".catalog")
        self.source_mod = importlib.import_module(PACKAGE+".source_registry")
        self.ws = importlib.import_module(PACKAGE+".bundle_websocket")
        for module in (".catalog", ".source_registry", ".bundle_websocket"):
            self.addCleanup(sys.modules.pop, PACKAGE+module, None)
        self.catalog = self.catalog_mod.SceneCatalog(self.hass)
        self.sources = self.source_mod.SourceRegistry(self.hass, self.catalog)
        self.hass.data.update({self.catalog_mod.CATALOG_KEY: self.catalog,
                               self.source_mod.SOURCES_KEY: self.sources})

    async def initialize(self):
        await self.catalog.initialize()
        await self.sources.initialize()

    async def test_migrate_private_old_store_once_and_preserve_ids(self):
        legacy = {"sources": fixture()["api_sources"]}
        self.persisted[self.source_mod.SOURCES_KEY] = deepcopy(legacy)
        await self.initialize()
        self.assertEqual(self.sources.sources, legacy["sources"])
        await self.sources.delete(S, self.sources.revision)
        self.assertEqual(self.persisted[self.source_mod.SOURCES_KEY], legacy)
        restarted = self.catalog_mod.SceneCatalog(self.hass)
        await restarted.initialize()
        sources = self.source_mod.SourceRegistry(self.hass, restarted)
        await sources.initialize()
        self.assertEqual(sources.sources, {})
        self.assertIs(sources.lock, restarted.lock)

    async def test_preview_confirmation_write_failure_and_atomic_recovery(self):
        await self.initialize()
        msg = {"id": 1, "document": json.dumps(portable()), "devices": {"one": "new", "two": None}}
        connection = types.SimpleNamespace(send_result=Mock(), send_error=Mock())
        original = deepcopy(self.catalog.data)
        self.ws._preview(self.hass, connection, msg)
        preview = connection.send_result.call_args.args[1]
        self.assertEqual(original, self.catalog.data)
        self.assertEqual(self.sources.sources, {})
        self.assertEqual(self.http.await_count, 0)
        await self.ws._apply(self.hass, connection, {**msg, "token": preview["token"], "confirm": False})
        self.assertEqual(connection.send_error.call_args.args[1], "confirmation_required")
        apply = {**msg, "token": preview["token"], "confirm": True}
        revision = self.sources.revision
        with patch.object(self.catalog.store, "async_save", AsyncMock(return_value=None)):
            await self.ws._apply(self.hass, connection, apply)
        self.assertEqual(self.catalog.data, original)
        self.assertEqual(self.persisted[self.catalog_mod.CATALOG_KEY], original)
        self.assertEqual(self.sources.revision, revision)
        self.assertTrue(self.entry.options["rotation_enabled"])
        # A successful retry commits both libraries together.
        await self.ws._apply(self.hass, connection, apply)
        self.assertIn(S, self.sources.sources)
        self.assertEqual(self.catalog.rotation_epoch(self.entry), 1)
        self.assertFalse(self.entry.options["rotation_enabled"])
        self.assertNotEqual(self.sources.revision, revision)
        await self.sources.tick()
        self.http.assert_not_awaited()  # protected imported URL not contacted
        restarted = self.catalog_mod.SceneCatalog(self.hass)
        await restarted.initialize()
        manager = self.source_mod.SourceRegistry(self.hass, restarted)
        await manager.initialize()
        self.assertEqual(restarted.data, self.catalog.data)
        self.assertTrue(manager.sources[S]["needs_headers"])
        await manager.save(S, {**manager.sources[S], "headers_mode": "replace",
                               "headers": {"X-Example": "new-fixture"}}, manager.revision)
        self.assertNotIn("needs_headers", manager.sources[S])
        await manager.tick()
        self.http.assert_awaited_once()
        self.assertEqual(manager.values[F], 1)
        # Old preview must never be accepted after the successful commit.
        await self.ws._apply(self.hass, connection, apply)
        self.assertEqual(connection.send_error.call_args.args[1], "conflict")

    async def test_unverified_write_fails_closed_and_recovers_on_restart(self):
        await self.initialize()
        before = deepcopy(self.catalog.data)
        data, _ = plan(portable(), before, devices={"new": "New HA"},
                       assignments={"one": "new", "two": None})
        self.read_failure = True
        with self.assertRaisesRegex(Exception, "could not be saved"):
            await self.catalog._publish_rotations(data)
        self.assertEqual(self.catalog.data, before)
        self.assertIn(S, self.persisted[self.catalog_mod.CATALOG_KEY]["api_sources"])
        self.read_failure = False
        with self.assertRaisesRegex(Exception, "unverified write"):
            await self.catalog._persist(before)
        restarted = self.catalog_mod.SceneCatalog(self.hass)
        await restarted.initialize()
        self.assertIn(S, restarted.data["api_sources"])
        self.assertIn("rotation", restarted.rotations)
        self.assertEqual(restarted.rotation_epoch(self.entry), 1)

    async def test_unrelated_catalog_commit_preserves_inflight_api_poll(self):
        self.persisted[self.source_mod.SOURCES_KEY] = {"sources": fixture(False)["api_sources"]}
        await self.initialize()
        started, resume = asyncio.Event(), asyncio.Event()
        async def fetch(_):
            started.set()
            await resume.wait()
            return {"value": 7}, None
        self.http.side_effect = fetch
        task = asyncio.create_task(self.sources.tick())
        await started.wait()
        await self.catalog.replace({"default": {"name": "Changed", "slots": {}}}, self.catalog.revision)
        resume.set()
        await task
        self.assertEqual(self.sources.values[F], 7)

    async def test_postcommit_sensor_failure_still_invalidates_rotation(self):
        await self.initialize()
        connection = types.SimpleNamespace(send_result=Mock(), send_error=Mock())
        msg = {"id": 1, "document": json.dumps(portable()), "devices": {"one": "new", "two": None}}
        self.ws._preview(self.hass, connection, msg)
        token = connection.send_result.call_args.args[1]["token"]
        with patch.object(self.sources, "_sync_entities", side_effect=RuntimeError("test")):
            with self.assertLogs("orbdeck_bundle_test.catalog", level="ERROR"):
                await self.ws._apply(self.hass, connection, {**msg, "token": token, "confirm": True})
        self.assertIn("warning", connection.send_result.call_args.args[1])
        self.assertFalse(self.entry.options["rotation_enabled"])
        self.assertIn(S, self.sources.sources)
        connection.send_error.assert_not_called()
