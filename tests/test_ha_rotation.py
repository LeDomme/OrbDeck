"""Pure tests for rotation configuration."""
import importlib.util
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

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

    def test_condition_validation_preserves_full_step_and_legacy_shape(self):
        condition = {"entity_id": "sensor.power", "operator": "gte", "value": 20}
        step = {"scene_id": "__clock__", "duration": 5, "condition": condition}
        normalized, error = rotation.normalize_rotation([step], {})
        self.assertIsNone(error)
        self.assertEqual(normalized, [step])
        self.assertIsNot(normalized[0]["condition"], condition)
        self.assertEqual(rotation.normalize_rotation([{"scene_id": "__clock__", "duration": 5}], {}),
                         ([{"scene_id": "__clock__", "duration": 5}], None))
        for bad in (None, {}, [], {**condition, "entity_id": "not-an-id"},
                    {**condition, "entity_id": "sensor." + "a"*250},
                    {**condition, "operator": []}, {**condition, "operator": "template"},
                    {**condition, "value": True}, {**condition, "value": "20"},
                    {**condition, "value": float("inf")}, {**condition, "value": 10**400},
                    {**condition, "extra": 1}, {**condition, "operator": "eq", "value": "x"*256},
                    {**condition, "operator": "ne", "value": ""}):
            with self.subTest(bad=str(bad)[:70]):
                self.assertEqual(rotation.normalize_rotation([{**step, "condition": bad}], {})[1],
                                 "invalid_rotation_condition")
        self.assertEqual(rotation.normalize_rotation([{**step, "conditions": []}], {})[1], "invalid_rotation_condition")
        self.assertEqual(rotation.load_rotation({"rotation": [{**step, "condition": None}]}, {}), [])

    def test_state_and_numeric_boundaries_fail_closed(self):
        def match(operator, value, state):
            return rotation.condition_matches({"entity_id": "sensor.test", "operator": operator, "value": value}, state)
        self.assertTrue(match("eq", "printing", "printing"))
        self.assertFalse(match("eq", "printing", "Printing"))
        self.assertTrue(match("ne", "printing", "idle"))
        for state in (None, "unknown", "unavailable"):
            self.assertFalse(match("ne", "printing", state))
            self.assertFalse(match("eq", state, state))
        for operator, result in (("gt", False), ("gte", True), ("lt", False), ("lte", True)):
            self.assertEqual(match(operator, 50, "50"), result)
        self.assertTrue(match("gt", 50, "50.01"))
        self.assertTrue(match("lt", -1, "-2.5"))
        for state in (None, "unknown", "unavailable", "NaN", "inf", "50 W", "", "off"):
            for operator in rotation.NUMBER_OPERATORS:
                self.assertFalse(match(operator, 0, state))

    def test_matching_step_single_bounded_scan_wraps_and_reads_each_entity_once(self):
        def step(value):
            return {"scene_id": "__clock__", "duration": 5,
                    "condition": {"entity_id": "sensor.test", "operator": "eq", "value": value}}
        states = Mock(return_value=SimpleNamespace(state="yes"))
        steps = [step("yes"), step("no"), step("also no")]
        self.assertEqual(rotation.next_matching_step(steps, 1, states), 0)
        states.assert_called_once_with("sensor.test")
        states.reset_mock()
        states.return_value = None
        self.assertIsNone(rotation.next_matching_step([step("no")]*40, 0, states))
        states.assert_called_once_with("sensor.test")
        # A normal step remains unconditional.
        self.assertEqual(rotation.next_matching_step(steps + [{"scene_id": "__clock__", "duration": 5}], 1, states), 3)
        self.assertIsNone(rotation.next_matching_step([], 0, states))

    def test_deleted_scene(self):
        options = {"rotation": [{"scene_id": "office", "duration": 30},
                                {"scene_id": "__clock__", "duration": 60}]}
        self.assertEqual(rotation.load_rotation(options, {}), [options["rotation"][1]])


if __name__ == "__main__":
    unittest.main()
