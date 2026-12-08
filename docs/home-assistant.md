# Home Assistant companion integration (experimental)

The companion reuses the already connected native ESPHome integration. It does not open a second connection, store device encryption keys, require MQTT, or replace OTA. Firmware at commit 80d8b7e or later is required.

## Marketplace installation (Home Assistant 2026.11 or later)

[![Open OrbDeck in the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=LeDomme&repository=OrbDeck&category=integration)

Alternatively, open Settings > Marketplace > Add from link and enter `https://github.com/LeDomme/OrbDeck`. Connect GitHub when prompted, select Integration if necessary, open OrbDeck and install it. Restart Home Assistant when prompted. Then add OrbDeck under Settings > Devices & services and configure the five slots as described below.

The repository must be public. The root `hacs.json` is the metadata format retained by the built-in Marketplace. During development, install the default branch if offered; the companion is experimental and has not been validated in a running HA instance. No catalog submission or release has been made yet.

## Manual installation (fallback)

1. Copy the complete `custom_components/orbdeck` directory from this repository into your Home Assistant configuration directory under `custom_components/orbdeck`. Keep the manifest, Python modules and translations together.
2. Restart Home Assistant (not the ESP32).
3. In Settings > Devices & services > Add integration, select OrbDeck. The ESPHome device must already be connected and its current user-defined actions registered.
4. Select the detected action prefix (for the test firmware: `orbdeck_test`).
5. Open Configure, select an orb (1–5 from left to right), and choose type, entity, label, unit, color, decimals and range. Repeat for other orbs. Choose disabled to clear a slot.
6. Press the new Show widgets (60 s) button or Show widgets until cleared button. Return to clock clears the override, not notifications. These buttons may also be used from automations.

Configuration is stored in HA config entries. The periodic dispatcher reads states every 15 seconds and refreshes the 60-second firmware TTL. The saved clock is never automatically overridden at startup. Sensor, gauge, progress, status and graph types use the current firmware's action contract. Numeric range is normalized on HA. A blank label uses the entity's name, a blank unit its unit attribute. Unsupported glyphs are replaced with question marks; text is limited to the firmware's capacities. Unavailable data stops refreshing, so an existing value becomes stale. Unconfigured slots are cleared once per dispatcher session. One config entry per action prefix; the prefix must remain stable.

Graphs collect up to 32 regular samples (about eight minutes) in HA memory. A graph starts as a sensor until two samples exist; no fabricated prehistory. Gaps and integration reload clear the corresponding history. No recorder backfill yet. No additional device flash usage.

## Preview limitations

- Discovery is via registered action prefixes, not automatic network discovery or hardware identity.
- One configured five-slot layout per device; named scenes, threshold colors, historical recorder queries, a dashboard editor and HACS packaging are later steps.
- Action dispatch is not a firmware acknowledgement. ESPHome remains responsible for connection and action validation.
- A disconnected device may report a stale value until its TTL expires. Reconfiguring or disabling a slot does not dismiss a currently active notification.
- Only a HA restart is needed to install this initial companion; later firmware changes may extend the protocol.

This is unvalidated on a running Home Assistant installation. Test on a spare device before using in critical automations.
