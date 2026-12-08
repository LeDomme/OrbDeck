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
TTL_SECONDS = 60
