"""Constants for the OrbDeck companion integration."""

DOMAIN = "orbdeck"
CONF_PREFIX = "prefix"
CONF_SLOTS = "slots"
CONF_ROTATION_ENABLED = "rotation_enabled"
CONF_ROTATION_EPOCH = "rotation_epoch"
KINDS = ("disabled", "sensor", "large", "status", "text", "gauge", "progress", "graph", "date", "calendar", "weather", "analog", "countdown", "span_value", "span_text", "span_progress", "span_graph")
MULTI_ORB_KINDS = ("span_progress", "span_text", "span_value", "span_graph")
COLORS = ("teal", "green", "amber", "red", "blue", "white")
REQUIRED_ACTIONS = (
    "set_widget_style", "set_graph_widget", "clear_widget",
    "set_scene_override", "clear_scene_override",
)
POLL_SECONDS = 15
EVENT_BATCH_SECONDS = 0.5
TTL_SECONDS = 60

GRAPH_PERIODS = (15, 30, 60, 180, 360, 720, 1440)
DEFAULT_GRAPH_MINUTES = 60

WEATHER_PERIODS = ("current", "today", "tomorrow", "day_after")

DATE_LANGUAGES = ("auto", "en", "de")

# Stable numeric firmware IDs. Append new icons rather than reordering.
WIDGET_ICONS = {
    "none": 0,
    "temperature": 1,
    "humidity": 2,
    "power": 3,
    "battery": 4,
    "wifi": 5,
    "computer": 6,
    "server": 7,
    "printer": 8,
    "fan": 9,
    "light": 10,
    "water": 11,
    "air": 12,
}
