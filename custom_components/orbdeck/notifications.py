"""Volatile per-device notification arbitration, independent of HA transport."""
import re
from uuid import uuid4

from .colors import normalize_color
from .formatting import pixel_text

LEASE_SECONDS = 30
MAX_NOTIFICATIONS = 16
PRIORITIES = {"low": 0, "normal": 1, "high": 2, "critical": 3}


def validate_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", value):
        raise ValueError("Notification ID must contain 1–64 letters, digits, dots, underscores or hyphens")
    return value


class NotificationQueue:
    def __init__(self):
        self.items = {}
        self.sequence = 0

    def prune(self, now, scenes):
        for key, item in list(self.items.items()):
            if ((item["expires"] is not None and now >= item["expires"])
                    or (item["content_type"] == "scene" and item["scene"] not in scenes)):
                del self.items[key]

    def put(self, data, scenes, now):
        key = validate_id(data.get("notification_id"))
        kind = data.get("content_type")
        priority = data.get("priority", "normal")
        duration = data.get("duration", 60)
        if kind not in ("text", "scene") or not isinstance(priority, str) or priority not in PRIORITIES:
            raise ValueError("Invalid content type or priority")
        if type(duration) not in (int, float) or not 0 <= duration <= 86400 or int(duration) != duration:
            raise ValueError("Duration must be a whole number from 0 to 86400 seconds")
        item = {"content_type": kind, "priority": PRIORITIES[priority],
                "expires": now + duration if duration else None}
        if kind == "text":
            text = data.get("message", "")
            if not isinstance(text, str) or not text.strip() or len(text) > 32:
                raise ValueError("Message must contain 1–32 characters")
            item["message"] = pixel_text(text, 32)
            item["color"] = normalize_color(data.get("color", "amber"))
            if not item["message"] or item["color"] is None:
                raise ValueError("Invalid notification text or color")
        else:
            scene = data.get("scene", "")
            if not isinstance(scene, str):
                raise ValueError("Choose an OrbDeck scene")
            if scene not in scenes:
                scene = next((key for key, cfg in scenes.items() if cfg["name"] == scene), None)
            if scene not in scenes:
                raise ValueError("Unknown OrbDeck scene")
            item["scene"] = scene
        self.prune(now, scenes)
        if key not in self.items and len(self.items) >= MAX_NOTIFICATIONS:
            raise ValueError("Notification queue full (16 active IDs)")
        self.sequence += 1
        item.update(token=uuid4().hex, sequence=self.sequence)
        self.items[key] = item

    def winner(self, now, scenes):
        self.prune(now, scenes)
        return max(self.items.values(), key=lambda item: (item["priority"], item["sequence"]), default=None)

    def deadline(self):
        return min((item["expires"] for item in self.items.values() if item["expires"] is not None), default=None)

    def dismiss(self, key):
        self.items.pop(validate_id(key), None)

    def clear(self):
        self.items.clear()
