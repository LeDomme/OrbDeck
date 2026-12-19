"""Pinned local MDI raster catalog. Only named, bounded bitmaps are accepted."""
import base64
import gzip
import json
from pathlib import Path
import re

MDI_SIZE = 24
MDI_BYTES = MDI_SIZE * MDI_SIZE // 8
MDI_VERSION = "7.4.47"
_NAME = re.compile(r"mdi:[a-z0-9][a-z0-9-]{0,62}")

# The catalog is generated from verified upstream inputs and shipped with the
# companion. It is read once on module import, never fetched or parsed on ESP32.
with gzip.open(Path(__file__).with_name("mdi_catalog.json.gz"), "rt", encoding="ascii") as _file:
    _CATALOG = json.load(_file)


def is_mdi_name(name):
    """Recognize only bounded canonical MDI names, not an arbitrary path or URL."""
    return isinstance(name, str) and len(name) <= 68 and _NAME.fullmatch(name) is not None


def has_mdi_icon(slot):
    return (isinstance(slot, dict) and slot.get("kind") == "sensor"
            and isinstance(slot.get("icon"), str) and slot["icon"].startswith("mdi:"))


def valid_mdi_icon(name):
    return is_mdi_name(name) and name in _CATALOG


def mdi_bitmap(name):
    """Return a fresh bounded list for HA's native int-array transport."""
    if not valid_mdi_icon(name):
        return None
    mask = base64.b64decode(_CATALOG[name], validate=True)
    return list(mask) if len(mask) == MDI_BYTES and any(mask) else None
