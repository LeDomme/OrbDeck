"""Pure tests for scene migration and persistence."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("orbdeck_scenes", Path(__file__).resolve().parents[1] / "custom_components/orbdeck/scenes.py")
scenes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scenes)


class SceneTest(unittest.TestCase):
    def test_legacy_migration(self):
        old = {"slots": {"1": {"label": "CO2"}}, "unrelated": True}
        result = scenes.load_scenes(old)
        self.assertEqual(result["default"]["slots"], old["slots"])
        result["default"]["slots"]["1"]["label"] = "New"
        self.assertEqual(old["slots"]["1"]["label"], "CO2")
        saved = scenes.scene_options(old, result)
        self.assertNotIn("slots", saved)
        self.assertTrue(saved["unrelated"])
        self.assertEqual(scenes.load_scenes(saved), result)

    def test_names(self):
        items = {"default": {"name": "Office", "slots": {}}}
        self.assertEqual(scenes.scene_name_error("office", items, "other"), "duplicate_scene_name")
        self.assertIsNone(scenes.scene_name_error("Office", items, "default"))
        self.assertEqual(scenes.scene_name_error("", items, "other"), "invalid_scene_name")
        self.assertIsNone(scenes.scene_name_error("Printing", items, "other"))


if __name__ == "__main__":
    unittest.main()
