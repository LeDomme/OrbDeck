"""Compile Nixie artwork into the firmware using ESPHome's existing Pillow dependency.

The original photos are downloaded at build time from pinned upstream blobs.
No original images or derived image arrays are redistributed by this repository.
"""
import logging

import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.core import CORE, EsphomeError

_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = cv.Schema({cv.Required("header"): cv.string_strict})


async def to_code(config):
    # Existing custom-header and procedural-only builds remain available.
    if config["header"] != "clock_assets_auto.h":
        return
    from .prepare import REV, build_header

    try:
        header, total = build_header(
            cache=CORE.relative_internal_path("orbdeck-artwork", CORE.name, REV),
            source_size=160,
            require_all=True,
        )
    except Exception as err:
        raise EsphomeError(f"OrbDeck Nixie artwork preparation failed: {err}") from err
    _LOGGER.info("OrbDeck artwork: 48 glyphs, %d packed bytes (160x160)", total)
    # This firmware's rendering lambdas call draw_nixie_group in setup().
    # The generated declarations must follow user includes but precede setup.
    CORE.add_global_after_includes(cg.RawStatement(header.removeprefix("#pragma once\n")))
