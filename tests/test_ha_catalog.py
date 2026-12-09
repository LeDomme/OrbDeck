"""Pure shared-scene import tests."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("catalog_scenes", Path(__file__).resolve().parents[1] / "custom_components/orbdeck/scenes.py")
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

class CatalogMigrationTest(unittest.TestCase):
    def test_import_and_collision(self):
        a = {"slots": {"1": {"label": "CO2"}}, "rotation": [{"scene_id": "default", "duration": 30}]}
        b = {"slots": {"1": {"label": "Power"}}}
        data = sc.merge_legacy_entries({}, [("old", a), ("new", b), ("blank", {})])
        self.assertEqual(len(data["scenes"]), 2)
        key = data["imports"]["new"]["default"]
        self.assertNotEqual(key, "default")
        self.assertEqual(data["scenes"][key]["name"], "Default (2)")
        self.assertEqual(data["scenes"][key]["slots"], b["slots"])
        self.assertEqual(sc.catalog_rotation_options(data, "old", a)["rotation"], a["rotation"])
        self.assertEqual(sc.catalog_rotation_options(data, "new", {"rotation": a["rotation"]})["rotation"][0]["scene_id"], key)
        self.assertEqual(sc.catalog_rotation_options(data, "new", {"rotation": a["rotation"], "catalog_rotation": True})["rotation"][0]["scene_id"], "default")
        self.assertEqual(sc.merge_legacy_entries(data, [("old", a), ("new", b)]), data)
        self.assertNotIn("scenes", a)

    def test_identical_and_deleted_not_reimported(self):
        a = {"scenes": {"one": {"name": "Office", "slots": {}}}}
        b = {"scenes": {"two": {"name": "Office", "slots": {}}}}
        data = sc.merge_legacy_entries({}, [("a", a), ("b", b)])
        self.assertEqual(len(data["scenes"]), 1)
        self.assertEqual(data["imports"]["b"]["two"], "one")
        data["scenes"] = {"other": {"name": "Other", "slots": {}}}
        self.assertEqual(sc.merge_legacy_entries(data, [("a", a)]), data)

    def test_import_over_limit(self):
        items = {"s"+str(i): {"name": "Scene "+str(i), "slots": {}} for i in range(105)}
        data = sc.merge_legacy_entries({}, [("a", {"scenes": items})])
        self.assertEqual(len(data["scenes"]), 105)

    def test_blank_new_entry_does_not_replace_catalog(self):
        data = sc.merge_legacy_entries({}, [("a", {"scenes": {"one": {"name":"Office","slots":{}}}}), ("b", {})])
        self.assertEqual(list(data["scenes"]), ["one"])
