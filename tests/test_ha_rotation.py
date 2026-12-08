"""Pure tests for rotation configuration."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("orbdeck_rotation", Path(__file__).resolve().parents[1] / "custom_components/orbdeck/rotation.py")
rotation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rotation)


class RotationTest(unittest.TestCase):
    def test_order_and_duplicates(self):
        steps = [{"scene_id": "__clock__", "duration": 120},
                 {"scene_id": "office", "duration": 30},
                 {"scene_id": "__clock__", "duration": 60}]
        self.assertEqual(rotation.normalize_rotation(steps, {"office": {}}), (steps, None))

    def test_validation(self):
        for duration in (0, 4, 3601, 5.5, float("nan")):
            self.assertEqual(rotation.normalize_rotation([{"scene_id": "__clock__", "duration": duration}], {})[1], "invalid_rotation_duration")
        self.assertEqual(rotation.normalize_rotation([{"scene_id": "missing", "duration": 5}], {})[1], "invalid_rotation_scene")
        self.assertEqual(rotation.normalize_rotation([{"scene_id": "__clock__", "duration": 5}]*41, {})[1], "rotation_limit")

    def test_deleted_scene(self):
        options = {"rotation": [{"scene_id": "office", "duration": 30},
                                {"scene_id": "__clock__", "duration": 60}]}
        self.assertEqual(rotation.load_rotation(options, {}), [options["rotation"][1]])


if __name__ == "__main__":
    unittest.main()
