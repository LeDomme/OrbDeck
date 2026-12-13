"""Pure notification queue tests with explicit monotonic times."""
import importlib
from pathlib import Path
import sys
import types
import unittest

PACKAGE = "orbdeck_notifications_test"
pkg = types.ModuleType(PACKAGE)
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/orbdeck")]
sys.modules[PACKAGE] = pkg
n = importlib.import_module(PACKAGE + ".notifications")


class NotificationQueueTest(unittest.TestCase):
    def setUp(self):
        self.queue = n.NotificationQueue()
        self.scenes = {"id": {"name": "Office", "slots": {}}}

    def put(self, identity, now=0, **extra):
        data = {"notification_id": identity, "content_type": "text", "message": "OK",
                "duration": 60, **extra}
        self.queue.put(data, self.scenes, now)

    def test_priority_ties_hidden_expiry_and_dismissal(self):
        self.put("a", duration=10)
        self.put("b", now=1, priority="high", duration=20)
        self.put("c", now=2, priority="high", duration=5)
        self.assertIs(self.queue.winner(2, self.scenes), self.queue.items["c"])
        self.assertEqual(self.queue.deadline(), 7)
        self.assertIs(self.queue.winner(7, self.scenes), self.queue.items["b"])
        self.assertIs(self.queue.winner(11, self.scenes), self.queue.items["b"])
        self.assertNotIn("a", self.queue.items)
        self.queue.dismiss("b")
        self.assertIsNone(self.queue.winner(12, self.scenes))

    def test_update_indefinite_and_scene_delete(self):
        self.put("scene", content_type="scene", scene="Office", duration=0)
        original = self.queue.items["scene"]["token"]
        self.assertEqual(self.queue.items["scene"]["scene"], "id")
        self.assertIsNone(self.queue.deadline())
        self.put("scene", now=4, content_type="scene", scene="id", duration=0)
        self.assertNotEqual(self.queue.items["scene"]["token"], original)
        self.assertEqual(len(self.queue.items), 1)
        self.assertIsNotNone(self.queue.winner(100000, self.scenes))
        self.assertIsNone(self.queue.winner(100001, {}))

    def test_validation_capacity_and_replace_at_capacity(self):
        for i in range(n.MAX_NOTIFICATIONS):
            self.put(str(i), duration=0)
        with self.assertRaisesRegex(ValueError, "queue full"):
            self.put("overflow")
        self.put("0", message="DRUCK FERTIG", duration=0, color=[12,34,56])
        self.assertEqual(self.queue.items["0"]["color"], "#0C2238")
        for data in ({"message": ""}, {"message": "a"*33}, {"duration": -1},
                     {"duration": 0.1}, {"priority": "other"}, {"color": "oops"},
                     {"content_type": "scene", "scene": "missing"}):
            with self.assertRaises(ValueError):
                self.put("0", **data)
        with self.assertRaises(ValueError):
            self.put("bad id")
        self.assertEqual(self.queue.items["0"]["message"], "DRUCK FERTIG")
        self.queue.clear()
        self.assertIsNone(self.queue.winner(0, self.scenes))
