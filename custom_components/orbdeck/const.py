"""Constants for the OrbDeck companion integration."""

DOMAIN = "orbdeck"
CONF_PREFIX = "prefix"
CONF_SLOTS = "slots"
KINDS = ("disabled", "sensor", "gauge", "progress", "status", "graph")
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
