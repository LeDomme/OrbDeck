# Home Assistant companion integration (experimental)

The companion reuses the already connected native ESPHome integration. It does not open a second connection, store device encryption keys, require MQTT, or replace OTA. Firmware at commit 80d8b7e or later is required.

## Marketplace installation (Home Assistant 2026.11 or later)

[![Open OrbDeck in the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=LeDomme&repository=OrbDeck&category=integration)

Alternatively, open Settings > Marketplace > Add from link and enter `https://github.com/LeDomme/OrbDeck`. Connect GitHub when prompted, select Integration if necessary, open OrbDeck and install it. Restart Home Assistant when prompted. Then add OrbDeck under Settings > Devices & services and configure the five slots as described below.

The repository must be public. The root `hacs.json` is the metadata format retained by the built-in Marketplace. The companion is experimental. Initial installation, live delivery, options persistence and reconnect after HA restart were verified on one installation. Install a published GitHub release when available; the release tag is the Marketplace version. A default-branch installation may instead show a commit hash. See [the changelog](../CHANGELOG.md). Catalog submission is a separate step.

For a complete step-by-step installation and usage guide, start with the [main README](../README.md).

## Release process

Keep the companion version in `custom_components/orbdeck/manifest.json` aligned with the release version, update `CHANGELOG.md`, run the HA companion unit tests, and publish a GitHub release for the tested commit. Use a release tag such as `v0.1.7`. Do not create a release for every development commit or run automatic firmware builds for companion-only updates. Local brand images belong in `custom_components/orbdeck/brand/`.

## Manual installation (fallback)

1. Copy the complete `custom_components/orbdeck` directory from this repository into your Home Assistant configuration directory under `custom_components/orbdeck`. Keep the manifest, Python modules and translations together.
2. Restart Home Assistant (not the ESP32).
3. In Settings > Devices & services > Add integration, select OrbDeck. The ESPHome device must already be connected and its current user-defined actions registered.
4. Select the detected action prefix (for the test firmware: `orbdeck_test`).
5. Open Configure, edit the Default scene or create a new scene, then use the five native expandable orb sections. Save the layout once. Choose disabled to clear a slot.
6. Select a named Widget scene, or press Show widgets (60 s) or Show widgets until cleared to activate the selected layout. Return to clock clears the override, not notifications. These buttons may also be used from automations.

Configuration is stored in HA config entries. The dispatcher subscribes only to configured HA entities. State changes are coalesced in a fixed 0.5-second window, and only affected slots are refreshed. Identical event payloads are suppressed. A full refresh every 15 seconds renews the 60-second firmware TTL and recovers after reconnect. Event and periodic updates share one lock; changes arriving during a send are queued for the next batch. Listeners and pending timers are removed on unload. The saved clock is never automatically overridden at startup. Sensor, gauge, progress, status and graph types use the current firmware's action contract. Numeric range is normalized on HA. Decimal places use a bounded integer number field (0–4); formatting automatically reduces precision when a value would exceed eight display glyphs. A blank label uses the entity's name, a blank unit its unit attribute. Unsupported glyphs are replaced with question marks; text is limited to the firmware's capacities. Unavailable data stops refreshing, so an existing value becomes stale. Unconfigured slots are cleared once per dispatcher session. One config entry per action prefix; the prefix must remain stable.

Graphs use Recorder state history over the selected 15, 30, 60, 180, 360, 720 or 1440 minute window (default 60 minutes, also for existing configurations). Up to 32 equally spaced points are sampled from recorded state changes, normalized to the configured minimum and maximum. Missing initial history and unavailable gaps are not fabricated; only the contiguous known suffix is sent. Recorder reads execute in its worker executor and are cached for 60 seconds for windows up to one hour, otherwise 300 seconds. The current displayed value updates on state changes; Recorder queries and regular RAM samples are independent of event frequency. The event path uses cached history and never triggers a database query. If no usable Recorder history exists, up to 32 live RAM samples (about eight minutes) are used instead; a single sample displays as a sensor. Graphs automatically fit the Y range to the observed history by default, with five percent visual padding; a constant series is drawn at mid-height. Disable automatic scaling for a fixed minimum/maximum. Gauge and progress always use the configured range. The dispatcher logs the history source when it changes, including a warning if it falls back to live RAM. Enable debug logging for OrbDeck to see Recorder row counts, raw range and normalized points; a successful Recorder query is independent of ESP32 uptime. No additional graph data storage on the ESP32.

## Named widget scenes

Configure up to 100 named five-orb layouts in the shared library (0.4.0 beta). The existing single layout automatically appears as Default, with all bindings and rules retained. Use the scene management menu to create, edit, duplicate or delete a layout. Scene names must be unique (case-insensitive), 1–40 characters. Deleting the final scene is not allowed.

The companion adds a Widget scene select entity. Selecting a scene pushes its data and activates the firmware Widgets override until cleared; use the standard `select.select_option` action in automations. Existing Show widgets buttons use the currently selected layout, including the 60-second timeout. Return to clock clears the override, not the selected layout or notifications. The select indicates the selected widget layout, not the actual firmware face. The selected scene ID is restored from HA entity state after restart/reload, falling back to the first saved layout if missing or deleted. Restoration does not activate the Widgets override: the firmware clock remains the base scene. Scene data lives in HA, not ESP32 flash. Version 0.3.0 stored layouts per companion entry; the 0.4.0 beta imports these into the shared catalog. A renamed device may require a new companion entry, but uses the same scene library after migration. Keep the old entry and back up HA until the migration is verified.

Only active layout entities are subscribed. Scene changes reset pending slot updates, graph history caches and duplicate-send tracking; unavailable slots in the new scene clear old data rather than showing the previous scene's values. Writes are serialized by the existing dispatcher lock. The named layout editor, switching, duplication, deletion, migration, live updates and selection restoration were verified on one physical installation.

## Scene rotation

Open Configure > Configure scene rotation to build an ordered playlist of up to 40 entries. Add a named layout or Clock (base face), set a duration from 5 to 3600 seconds, and drag entries to reorder. Repeated entries are allowed. The playlist is saved in HA options using stable scene IDs; renaming retains references and deleting a scene removes its steps.

Turn on the Scene rotation switch to start from the first step; at least two steps are required. Clock steps clear the widget override, so the existing base clock face is used. Widget steps push the selected layout and use a finite firmware timeout equal to the step duration. If HA stops, the last widget override expires to the base clock without depending on HA. Switching the rotation off returns to the clock. Manually selecting a scene or pressing an existing Show widgets / Return to clock button stops rotation. Configuration reload and HA restart stop rotation; the playlist remains saved but the switch is not restored to on. Notifications retain priority and rotation time continues while they are shown. On action failure rotation stops; it does not automatically resume. The Widget scene select tracks the selected widget layout even during clock steps; the rotation switch exposes current step and position.

## Visual scene editor (0.3.0 beta)

The local OrbDeck sidebar panel is available to Home Assistant administrators after installation and restart. Beta 2 fixes a custom-element property collision and restores the native gear/options route; the panel is accessed from the sidebar. Beta 3 registers an OrbDeck-owned device using a stable identifier and links it to the verified native ESPHome device via its device ID. HA 2026.11 device ownership is scoped to config entries; a shared MAC does not merge them. The five companion entities retain their existing unique IDs and options. The companion device is registered even if ESPHome is not yet connected; reload after connection to establish a missing native link. Choose a scene from the shared library, click any of the five preview orbs, and edit its entity, type, colors, labels, ranges and rules. Create or duplicate a scene directly. Changes stay in the browser until Save scene, which validates the five slots and saves to the shared catalog. A revision check prevents overwriting configuration that changed since loading the editor. Scene edits refresh loaded dispatchers without a reload; changing the effective rotation playlist stops that rotation. Native scene management and rotation configuration remain available.

Beta 4 separates scene-level settings from orb-level controls. It uses HA's native entity selector with an optional numeric-source filter (a manual full entity ID field is a fallback if the component cannot load), grouped unit presets, automatic entity unit or custom label, and single-choice decimal buttons. Unit overrides are display text only; no numeric conversion is performed. Existing blank/nonblank unit values retain their automatic/override semantics. The custom monochrome sidebar icon is registered through the local frontend extra-module API. Preview-only empty states distinguish disabled slots, missing source and unavailable data.

The first preview uses approximate browser text rendering and the current HA entity states. Graphs show recent real state changes collected in the open browser, not Recorder history. Actual firmware graphs still use the configured Recorder window. No external libraries, services or firmware modifications. Native deletion and rotation controls are unchanged. All 36 companion unit tests and the JavaScript syntax check passed for beta 1. Beta 3 rendering, native configuration and the owned device entry were confirmed. Beta 4 editor rendering, native entity selection and saving were confirmed.

## Dynamic colors and status mappings

The single-page options form exposes a native editable list of zero to ten rules inside each orb section. Add, edit or remove rules directly; the count is implicit. Status widgets show state mappings; numeric widgets show color thresholds. Existing 0.1.3 and 0.1.4 settings are automatically adapted when displayed and saved; no reconfiguration required. Home Assistant's native object selector opens a small item editor for adding/editing a rule, rather than a separate flow step.

For numeric widgets the accent color is the fallback below the first threshold. Each threshold applies inclusively; the highest matching threshold wins. Thresholds must be finite and unique, and may be entered in any order. For example, base green, 1000 ppm amber, 1500 ppm red. Use one threshold for a simple warning or up to ten for finer bands. Rules use the raw unrounded value, not normalized graph/gauge percentage. Graphs use the current value for the entire curve. Non-numeric values keep the base accent color.

Status widgets support up to ten unique raw-state matches (case-insensitive), e.g. `on` → ONLINE / green, `off` → OFFLINE / red. Unmatched states use the normal displayed value and accent color. Blank custom text uses the ordinary state. Missing/unknown/unavailable data keeps the existing TTL/stale behavior and is never mapped to OFFLINE automatically. No firmware update required.

## Preview limitations

- Discovery is via registered action prefixes, not automatic network discovery or hardware identity.
- Up to 100 five-slot scenes in the shared library (0.4.0 beta); the visual editor is currently a beta and public catalog submission is a later step. Rotation was confirmed on one physical installation.
- Action dispatch is not a firmware acknowledgement. ESPHome remains responsible for connection and action validation.
- A disconnected device may report a stale value until its TTL expires. Reconfiguring or disabling a slot does not dismiss a currently active notification.
- Only a HA restart is needed to install this initial companion; later firmware changes may extend the protocol.

Initial companion setup, configuration, live state delivery, return to clock and HA restart were verified on one installation. The circle-aware layout, graph display with automatic scaling and progress widget using a HA number helper were also confirmed. Recorder source logs have not been independently checked. Initial dynamic styles and variable-count rules were confirmed; the single-page form was also confirmed. The revised decimal input was confirmed. Near-real-time event-driven delivery was also confirmed on the same installation. Test before using in critical automations.

## RGB and disabled displays (beta 5)

The native forms use HA RGB selectors; the visual editor uses the HA light-style wheel described below. Both support base and rule colors. Existing named colors are preserved; the dispatcher sends hex RGB strings to extended firmware, falling back to the closest original named color otherwise. The new `set_empty_widget` action is the capability marker. Disabled slots may be blank, NO DATA, DISABLED or custom text up to eight glyphs. Default NO DATA remains compatible with old scenes. Nondefault modes are persisted per disabled slot, do not subscribe to a source entity, and are refreshed with the normal heartbeat. Older firmware uses NO DATA. Expired empty-display state falls back to NO DATA. Black means software blanking only. Beta 5 UI/firmware validation is pending.

## In-editor color wheel (beta 6)

The visual editor opens a local modal for base and rule colors. It loads HA's own `ha-hs-color-picker` through the lazy light more-info module, without creating or controlling a light entity. Hue/saturation, color brightness, exact HEX and quick presets edit the unsaved scene preview; Apply retains the draft and Cancel restores the original value. Saving the scene remains a separate action. If the HA internal component cannot load, HEX and presets remain available. Native configuration forms retain the standard color_rgb selector. No firmware or persistent schema changes. The in-editor color wheel was confirmed working by the hardware tester. Full final regression tests and individual disabled-display modes have not yet been reported.

## Shared scene library (0.4.0 beta 1)

Scenes are persisted in HA's versioned `orbdeck.scene_catalog` storage, separate from ESPHome and companion entries. Existing entry options are imported once, including disabled entries; matching layouts are reused, conflicting IDs receive new IDs and conflicting names receive a suffix. Legacy options remain intact. Migration records map old scene IDs for existing rotation playlists and restored selections. All devices see the same scene names and layouts, while each device retains its own selected scene and rotation. The visual editor no longer requires a device selector; native scene editing uses the same catalog and checks revisions. Saved edits refresh loaded dispatchers without recreating their entities; changing a playlist through scene removal stops the affected rotation. New scenes can be created without a connected device while the integration is loaded. A removed legacy entry cannot be recovered without a backup. Back up HA and verify imports before removing entries. This beta's migration, storage and browser behavior require practical validation.

Beta 2 places scene selection and scene name side by side in the designer, stacking them on narrow screens. The redundant shared-library banner is removed. Scene storage and firmware are unchanged.

Beta 1 practical test: new shared scene creation and saving, the HA color wheel, and scene persistence across HA restart were confirmed. The old device integration entry had already been deleted, so legacy-scene migration could not be verified in this test. Multi-device dispatch and independent rotation remain to be tested.
