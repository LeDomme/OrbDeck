# Home Assistant companion integration (experimental)

The companion reuses the already connected native ESPHome integration. It does not open a second connection, store device encryption keys, require MQTT, or replace OTA. Firmware at commit 80d8b7e or later is required.

## Marketplace installation (Home Assistant 2026.11 or later)

[![Open OrbDeck in the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=LeDomme&repository=OrbDeck&category=integration)

Alternatively, open Settings > Marketplace > Add from link and enter `https://github.com/LeDomme/OrbDeck`. Connect GitHub when prompted, select Integration if necessary, open OrbDeck and install it. Restart Home Assistant when prompted. Then add OrbDeck under Settings > Devices & services and configure the five slots as described below.

The repository must be public. The root `hacs.json` is the metadata format retained by the built-in Marketplace. During development, install the default branch if offered; the companion is experimental. Initial installation, live delivery, options persistence and reconnect after HA restart were verified on one installation. No catalog submission or release has been made yet.

## Manual installation (fallback)

1. Copy the complete `custom_components/orbdeck` directory from this repository into your Home Assistant configuration directory under `custom_components/orbdeck`. Keep the manifest, Python modules and translations together.
2. Restart Home Assistant (not the ESP32).
3. In Settings > Devices & services > Add integration, select OrbDeck. The ESPHome device must already be connected and its current user-defined actions registered.
4. Select the detected action prefix (for the test firmware: `orbdeck_test`).
5. Open Configure, select an orb (1–5 from left to right), and choose type, entity, label, unit, color, decimals and range. Repeat for other orbs. Choose disabled to clear a slot.
6. Press the new Show widgets (60 s) button or Show widgets until cleared button. Return to clock clears the override, not notifications. These buttons may also be used from automations.

Configuration is stored in HA config entries. The periodic dispatcher reads states every 15 seconds and refreshes the 60-second firmware TTL. The saved clock is never automatically overridden at startup. Sensor, gauge, progress, status and graph types use the current firmware's action contract. Numeric range is normalized on HA. A blank label uses the entity's name, a blank unit its unit attribute. Unsupported glyphs are replaced with question marks; text is limited to the firmware's capacities. Unavailable data stops refreshing, so an existing value becomes stale. Unconfigured slots are cleared once per dispatcher session. One config entry per action prefix; the prefix must remain stable.

Graphs use Recorder state history over the selected 15, 30, 60, 180, 360, 720 or 1440 minute window (default 60 minutes, also for existing configurations). Up to 32 equally spaced points are sampled from recorded state changes, normalized to the configured minimum and maximum. Missing initial history and unavailable gaps are not fabricated; only the contiguous known suffix is sent. Recorder reads execute in its worker executor and are cached for 60 seconds for windows up to one hour, otherwise 300 seconds. The current displayed value still updates every 15 seconds. If no usable Recorder history exists, up to 32 live RAM samples (about eight minutes) are used instead; a single sample displays as a sensor. Graphs automatically fit the Y range to the observed history by default, with five percent visual padding; a constant series is drawn at mid-height. Disable automatic scaling for a fixed minimum/maximum. Gauge and progress always use the configured range. The dispatcher logs the history source when it changes, including a warning if it falls back to live RAM. Enable debug logging for OrbDeck to see Recorder row counts, raw range and normalized points; a successful Recorder query is independent of ESP32 uptime. No additional graph data storage on the ESP32.

## Dynamic colors and status mappings

After the normal widget configuration, numeric widget types offer an optional three-band color rule. Configure two ordered thresholds and three independent colors. Below threshold 1 uses the low color, at or above threshold 1 uses the middle color, and at or above threshold 2 uses the high color. Rules use the raw value, not rounded display text or normalized graph/gauge percentage. Example: CO2 below 1000 ppm green, 1000–1499 ppm amber, at least 1500 ppm red. Reverse colors for measurements where lower values are undesirable. Graphs use the current value to choose one accent color for the entire curve. Non-numeric values keep the base accent color.

Status widgets instead offer two configurable raw-state matches (case-insensitive), e.g. `on` → ONLINE / green and `off` → OFFLINE / red. Unmatched states use their normal displayed value and accent color. Blank custom text uses the ordinary state. Missing/unknown/unavailable data keeps the existing TTL/stale behavior and is never mapped to OFFLINE automatically. Both new options are disabled by default, so old layouts retain their behavior. No firmware update required.

## Preview limitations

- Discovery is via registered action prefixes, not automatic network discovery or hardware identity.
- One configured five-slot layout per device; named scenes, event-driven updates, a dashboard editor and public catalog submission are later steps.
- Action dispatch is not a firmware acknowledgement. ESPHome remains responsible for connection and action validation.
- A disconnected device may report a stale value until its TTL expires. Reconfiguring or disabling a slot does not dismiss a currently active notification.
- Only a HA restart is needed to install this initial companion; later firmware changes may extend the protocol.

Initial companion setup, configuration, live state delivery, return to clock and HA restart were verified on one installation. The circle-aware layout, graph display with automatic scaling and progress widget using a HA number helper were also confirmed. Recorder source logs have not been independently checked. Dynamic styles still need HA validation. Test before using in critical automations.
