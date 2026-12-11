"""Visual editor validation and optimistic revision tests."""
import importlib
from pathlib import Path
import sys
import types
import unittest

PACKAGE = "orbdeck_editor_test"
pkg = types.ModuleType(PACKAGE)
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/orbdeck")]
sys.modules[PACKAGE] = pkg
editor = importlib.import_module(PACKAGE + ".editor_data")


class EditorTest(unittest.TestCase):
    def test_mixed_widget_roundtrip(self):
        slots = {str(i): editor.normalize_slot({"kind": "disabled"})[0] or {"kind": "disabled"} for i in range(1, 6)}
        forms = [
            {"kind": "weather", "entity_id": "weather.home", "weather_period": "tomorrow"},
            {"kind": "date", "date_language": "de"},
            {"kind": "calendar", "entity_id": "calendar.home", "label": "PRIVATE"},
            {"kind": "sensor", "entity_id": "sensor.print", "icon": "printer", "unit": "%"},
            {"kind": "large", "entity_id": "sensor.power", "unit": "W"},
        ]
        from orbdeck_editor_test.options import slot_form_values
        for i, form in enumerate(forms, 1):
            cfg, error = editor.normalize_slot(form)
            self.assertIsNone(error)
            slots[str(i)] = slot_form_values(cfg)
        options, key = editor.save_layout({}, "default", "Mixed", slots)
        saved = options["scenes"][key]["slots"]
        for i, form in enumerate(forms, 1):
            self.assertEqual(saved[str(i)], editor.normalize_slot(form)[0])
        slots["4"]["icon"] = "invalid"
        with self.assertRaisesRegex(ValueError, "Orb 4: invalid_widget_icon"):
            editor.save_layout(options, key, "Mixed", slots)

    def test_calendar_slot(self):
        slots = {str(i): {"kind": "disabled"} for i in range(1, 6)}
        slots["1"] = {"kind": "calendar", "entity_id": "calendar.home", "color": "teal", "label": "PRIVATE"}
        options, key = editor.save_layout({}, "default", "Calendar", slots)
        self.assertEqual(options["scenes"][key]["slots"]["1"], slots["1"])
        slots["1"]["entity_id"] = "sensor.test"
        with self.assertRaisesRegex(ValueError, "invalid_calendar_entity"):
            editor.save_layout(options, key, "Calendar", slots)

    def test_date_without_entity(self):
        slots = {str(i): {"kind": "disabled"} for i in range(1, 6)}
        slots["1"] = {"kind": "date", "date_language": "de", "color": "teal"}
        options, key = editor.save_layout({}, "default", "Date", slots)
        self.assertEqual(options["scenes"][key]["slots"]["1"], slots["1"])

    def test_create_and_preserve_rotation(self):
        old = {"slots": {}, "rotation": [{"scene_id": "default", "duration": 30}]}
        slots = {str(i): {"kind": "disabled"} for i in range(1, 6)}
        new, scene_id = editor.save_layout(old, None, "Office", slots)
        self.assertEqual(new["scenes"][scene_id]["name"], "Office")
        self.assertEqual(new["rotation"], old["rotation"])
        self.assertNotIn("scenes", old)
        self.assertNotEqual(editor.options_revision(old), editor.options_revision(new))

    def test_invalid_slots_and_duplicate_name(self):
        with self.assertRaises(ValueError):
            editor.save_layout({}, None, "Office", {})
        slots = {str(i): {"kind": "disabled"} for i in range(1, 6)}
        with self.assertRaises(ValueError):
            editor.save_layout({}, None, "Default", slots)

    def test_valid_edit_and_invalid_rule(self):
        slots = {str(i): {"kind": "disabled"} for i in range(1, 6)}
        slots["1"] = {"kind": "sensor", "entity_id": "sensor.test", "color": "teal",
                      "graph_minutes": 60, "graph_auto_scale": True, "decimals": 2,
                      "threshold_rules": [{"threshold": 10, "color": "red"}]}
        options, key = editor.save_layout({}, "default", "Office", slots)
        self.assertEqual(options["scenes"][key]["slots"]["1"]["decimals"], 2)
        slots["1"]["threshold_rules"] = ["invalid"]
        with self.assertRaises(ValueError):
            editor.save_layout(options, key, "Office", slots)

    def test_editor_rejects_partial_entity_id(self):
        slots = {str(i): {"kind": "disabled"} for i in range(1, 6)}
        slots["1"] = {"kind": "sensor", "entity_id": "a", "color": "teal",
                      "graph_minutes": 60, "graph_auto_scale": True}
        with self.assertRaisesRegex(ValueError, "invalid entity ID"):
            editor.save_layout({}, "default", "Office", slots)
        slots["1"]["entity_id"] = "sensor.valid"
        options, key = editor.save_layout({}, "default", "Office", slots)
        self.assertEqual(options["scenes"][key]["slots"]["1"]["entity_id"], "sensor.valid")

    def test_delete_shared_scene_without_mutating_snapshot(self):
        scenes = {"default": {"name": "Default", "slots": {}},
                  "office": {"name": "Office", "slots": {}}}
        result = editor.delete_layout(scenes, "office")
        self.assertEqual(list(result), ["default"])
        self.assertIn("office", scenes)
        result["default"]["name"] = "Changed"
        self.assertEqual(scenes["default"]["name"], "Default")
        self.assertNotEqual(editor.options_revision(scenes), editor.options_revision(result))

    def test_delete_rejects_last_or_unknown_scene(self):
        scenes = {"default": {"name": "Default", "slots": {}}}
        with self.assertRaisesRegex(ValueError, "last_scene"):
            editor.delete_layout(scenes, "default")
        with self.assertRaisesRegex(ValueError, "unknown_scene"):
            editor.delete_layout(scenes, "missing")


    def test_rotation_options_preserve_other_device_settings(self):
        old = {"rotation": [{"scene_id": "default", "duration": 30}],
               "slots": {"1": {"kind": "sensor"}}, "unrelated": "keep"}
        scenes = {"default": {"name": "Default", "slots": {}}}
        steps = [{"scene_id": "__clock__", "duration": 120},
                 {"scene_id": "default", "duration": 20},
                 {"scene_id": "default", "duration": 15}]
        result = editor.save_rotation_options(old, scenes, steps,
                                              editor.rotation_revision(old))
        self.assertEqual(result["rotation"], steps)
        self.assertTrue(result["catalog_rotation"])
        self.assertEqual(result["slots"], old["slots"])
        self.assertEqual(result["unrelated"], "keep")
        self.assertNotEqual(editor.rotation_revision(old), editor.rotation_revision(result))
        self.assertNotIn("catalog_rotation", old)

    def test_rotation_rejects_stale_revision_and_invalid_steps(self):
        old = {"rotation": []}
        scenes = {"default": {"name": "Default", "slots": {}}}
        revision = editor.rotation_revision(old)
        with self.assertRaisesRegex(ValueError, "rotation_conflict"):
            editor.save_rotation_options(old, scenes, [], "stale")
        with self.assertRaisesRegex(ValueError, "invalid_rotation_scene"):
            editor.save_rotation_options(old, scenes, [{"scene_id": "missing", "duration": 30}], revision)
        with self.assertRaisesRegex(ValueError, "invalid_rotation_duration"):
            editor.save_rotation_options(old, scenes, [{"scene_id": "default", "duration": 4}], revision)
        self.assertEqual(editor.save_rotation_options(old, scenes, [], revision)["rotation"], [])
