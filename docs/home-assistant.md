# Home Assistant companion integration (experimental)

The companion reuses the already connected native ESPHome integration. It does not open a second connection, store device encryption keys, require MQTT, or replace OTA. Firmware at commit 80d8b7e or later is required.

## Marketplace installation (Home Assistant 2026.11 or later)

[![Open OrbDeck in the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=LeDomme&repository=OrbDeck&category=integration)

Alternatively, open Settings > Marketplace > Add from link and enter `https://github.com/LeDomme/OrbDeck`. Connect GitHub when prompted, select Integration if necessary, open OrbDeck and install it. Restart Home Assistant when prompted. Then add OrbDeck under Settings > Devices & services and configure the five slots as described below.

The repository must be public. The root `hacs.json` is the metadata format retained by the built-in Marketplace. The v0.4.0 companion has been exercised on one installation; extended multi-device and legacy migration checks remain deferred. Initial installation, live delivery, options persistence and reconnect after HA restart were verified on one installation. Install a published GitHub release when available; the release tag is the Marketplace version. A default-branch installation may instead show a commit hash. See [the changelog](../CHANGELOG.md). Catalog submission is a separate step.

For a complete step-by-step installation and usage guide, start with the [main README](../README.md).

## Release process

Keep the companion version in `custom_components/orbdeck/manifest.json` aligned with the release version, update `CHANGELOG.md`, run the HA companion unit tests, and publish a GitHub release for the tested commit. Use a release tag such as `v0.1.7`. Do not create a release for every development commit or run automatic firmware builds for companion-only updates. Local brand images belong in `custom_components/orbdeck/brand/`.

## Manual installation (fallback)

1. Copy the complete `custom_components/orbdeck` directory from this repository into your Home Assistant configuration directory under `custom_components/orbdeck`. Keep the manifest, Python modules and translations together.
2. Restart Home Assistant (not the ESP32).
3. In Settings > Devices & services > Add integration, select OrbDeck. The ESPHome device must already be connected and its current user-defined actions registered.
4. Select the detected action prefix (for the test firmware: `orbdeck_test`).
5. Open Configure, edit the Default scene or create a new scene, then use the five native expandable orb sections. Save the layout once. Choose disabled to clear a slot.
6. Select a named Widget scene for regular presentation, or call the unified notification action for a temporary layout without changing the selection. Return to clock clears the regular override, not notifications.

Configuration is stored in HA config entries. The dispatcher subscribes only to configured HA entities. State changes are coalesced in a fixed 0.5-second window, and only affected slots are refreshed. Identical event payloads are suppressed. A full refresh every 15 seconds renews the 60-second firmware TTL and recovers after reconnect. Event and periodic updates share one lock; changes arriving during a send are queued for the next batch. Listeners and pending timers are removed on unload. The saved clock is never automatically overridden at startup. Sensor, gauge, progress, status and graph types use the current firmware's action contract. Numeric range is normalized on HA. Decimal places use a bounded integer number field (0–4); formatting automatically reduces precision when a value would exceed eight display glyphs. A blank label uses the entity's name, a blank unit its unit attribute. Unsupported glyphs are replaced with question marks; text is limited to the firmware's capacities. Unavailable data stops refreshing, so an existing value becomes stale. Unconfigured slots are cleared once per dispatcher session. One config entry per action prefix; the prefix must remain stable.

Graphs use Recorder state history over the selected 15, 30, 60, 180, 360, 720 or 1440 minute window (default 60 minutes, also for existing configurations). Up to 32 equally spaced points are sampled from recorded state changes, normalized to the configured minimum and maximum. Missing initial history and unavailable gaps are not fabricated; only the contiguous known suffix is sent. Recorder reads execute in its worker executor and are cached for 60 seconds for windows up to one hour, otherwise 300 seconds. The current displayed value updates on state changes; Recorder queries and regular RAM samples are independent of event frequency. The event path uses cached history and never triggers a database query. If no usable Recorder history exists, up to 32 live RAM samples (about eight minutes) are used instead; a single sample displays as a sensor. Graphs automatically fit the Y range to the observed history by default, with five percent visual padding; a constant series is drawn at mid-height. Disable automatic scaling for a fixed minimum/maximum. Gauge and progress always use the configured range. The dispatcher logs the history source when it changes, including a warning if it falls back to live RAM. Enable debug logging for OrbDeck to see Recorder row counts, raw range and normalized points; a successful Recorder query is independent of ESP32 uptime. No additional graph data storage on the ESP32.

## Named widget scenes

Configure up to 100 named five-orb layouts in the shared library (0.4.0 beta). The existing single layout automatically appears as Default, with all bindings and rules retained. Use the scene management menu to create, edit, duplicate or delete a layout. Scene names must be unique (case-insensitive), 1–40 characters. Deleting the final scene is not allowed.

The companion adds a Widget scene select entity. Selecting a scene pushes its data and activates the firmware Widgets override until cleared; use the standard `select.select_option` action in automations. Use the unified notification action for temporary display of any saved layout. Return to clock clears the override, not the selected layout or notifications. The select indicates the selected widget layout, not the actual firmware face. The selected scene ID is restored from HA entity state after restart/reload, falling back to the first saved layout if missing or deleted. Restoration does not activate the Widgets override: the firmware clock remains the base scene. Scene data lives in HA, not ESP32 flash. Version 0.3.0 stored layouts per companion entry; the 0.4.0 beta imports these into the shared catalog. A renamed device may require a new companion entry, but uses the same scene library after migration. Keep the old entry and back up HA until the migration is verified.

Only active layout entities are subscribed. Scene changes reset pending slot updates, graph history caches and duplicate-send tracking; unavailable slots in the new scene clear old data rather than showing the previous scene's values. Writes are serialized by the existing dispatcher lock. The named layout editor, switching, duplication, deletion, migration, live updates and selection restoration were verified on one physical installation.

## Scene rotation

Historical per-device rotation flow (superseded by the shared library in 0.6.0 beta 10): from beta 7, open the designer's Rotation view from the top navigation and select a device. Add a named layout or Clock (base face), set a duration from 5 to 3600 seconds, and reorder with the up/down buttons. Save separately from shared scene edits. The native Configure > Configure scene rotation form remains available with drag reordering. Both support up to 40 entries. Repeated entries are allowed. The playlist is saved in HA options using stable scene IDs; renaming retains references and deleting a scene removes its steps.

Turn on the Scene rotation switch to start from the first step; at least two steps are required. Clock steps clear the widget override, so the existing base clock face is used. Beta 7 widget steps send all five prepared slots in a single firmware action with a finite timeout equal to the configured duration plus five seconds of handoff margin. The HA timer uses the configured duration. Older firmware uses sequential updates with the same bounded margin. If HA stops, the last widget override expires to the base clock without depending on HA. Switching the rotation off returns to the clock. Manually selecting a scene or pressing Return to clock stops rotation; unified notifications do not. From beta 8, configuration reload and HA restart preserve the enabled state per config entry. After restart the first step starts on a regular 15-second heartbeat once ESPHome actions are available; failed startup calls are retried on subsequent heartbeats. The switch remains on with `rotation_pending: true` until successful start. Explicit off, manual controls and changed playlists persistently disable rotation. A previously saved playlist with fewer than two valid steps is disabled instead of restored. On the first upgrade from older versions, enable rotation once to store the new preference. The current step and timer remain volatile. Notifications retain priority and rotation time continues while they are shown. On action failure during an already-running rotation, rotation stops and is persistently disabled; a pending startup restoration is retried instead. The Widget scene select tracks the selected widget layout even during clock steps; the rotation switch exposes current step and position.

## Visual scene editor (0.3.0 beta)

The local OrbDeck sidebar panel is available to Home Assistant administrators after installation and restart. Beta 2 fixes a custom-element property collision and restores the native gear/options route; the panel is accessed from the sidebar. Beta 3 registers an OrbDeck-owned device using a stable identifier and links it to the verified native ESPHome device via its device ID. HA 2026.11 device ownership is scoped to config entries; a shared MAC does not merge them. The five companion entities retain their existing unique IDs and options. The companion device is registered even if ESPHome is not yet connected; reload after connection to establish a missing native link. Choose a scene from the shared library, click any of the five preview orbs, and edit its entity, type, colors, labels, ranges and rules. Create or duplicate a scene directly. Changes stay in the browser until Save scene, which validates the five slots and saves to the shared catalog. Scene editing is temporarily locked while saving, importing, deleting or reloading a scene, so edits cannot be lost while the server is responding. A revision check prevents overwriting configuration that changed since loading the editor. Scene edits refresh loaded dispatchers without a reload; changing the effective rotation playlist stops that rotation. Native scene management and rotation configuration remain available.

Beta 4 separates scene-level settings from orb-level controls. It uses HA's native entity selector with an optional numeric-source filter (a manual full entity ID field is a fallback if the component cannot load), grouped unit presets, automatic entity unit or custom label, and single-choice decimal buttons. Unit overrides are display text only; no numeric conversion is performed. Existing blank/nonblank unit values retain their automatic/override semantics. The custom monochrome sidebar icon is registered through the local frontend extra-module API. Preview-only empty states distinguish disabled slots, missing source and unavailable data.

Before 0.4.0 beta 3 the preview used approximate browser text rendering. Beta 3 uses the firmware bitmap font and integer widget layout at 100% brightness, with RGB565 quantization. Beta 4 uses the same Recorder query and selected window as the device dispatcher; browser samples remain the fallback. No external libraries, services or firmware modifications. Beta 5 adds confirmation-based shared scene deletion in the designer with last-scene and revision protection; beta 7 separates Scenes and Rotation into independent views. All 36 companion unit tests and the JavaScript syntax check passed for beta 1. Beta 3 rendering, native configuration and the owned device entry were confirmed. Beta 4 editor rendering, native entity selection and saving were confirmed.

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

## Firmware-matched widget preview (0.4.0 beta 3)

The designer now rasterizes the logical 240 × 240 display with the same 54 bitmap glyphs, text bands, circle constraints, gauge-dot coordinates and integer progress/graph geometry as `firmware/clock_renderer.h` and `firmware/widget_layout.h`. RGB channels are quantized to 5/6/5 bits and expanded for the browser. The canvas is round-clipped and uses pixelated scaling. The preview assumes full brightness and a new scene with current HA values; it does not simulate device TTL, hardware color response or per-device brightness. Beta 4 obtains raw Recorder samples via an admin-only WebSocket command using the same history helper as the dispatcher. The browser caches by entity and window for 60 or 300 seconds, shares duplicate queries across slots, and uses 15-second browser samples if no usable Recorder data exists. Graphs use firmware-compatible scaling and 5% auto-scale margins; fewer than two observations render a normal sensor value. The preview indicates the source and does not send anything to the device. Separate refresh times and live fallbacks can produce slightly different curves. The frontend preview test checks constants against the actual firmware source and exercises representative raster operations. Firmware is unchanged; beta 3 side-by-side layout was confirmed by the tester except for graph history. Beta 4 graph validation is pending.


## Shared scene deletion (0.4.0 beta 5)

Select a saved scene and click Delete scene. The confirmation warns about all devices, ignored rotation references and any unsaved edits. The admin-only WebSocket endpoint checks the catalog revision and refuses to delete the final scene. The existing catalog replacement path persists the change and updates loaded dispatchers. A device selecting the deleted scene falls back to the first remaining scene; affected effective playlists omit the missing scene and stop if changed. Archived legacy options are retained. The designer reloads a remaining scene after successful deletion. Beta 5 deletion was confirmed by the tester. Beta 7 puts rotation setup in its own top-level view.


## Per-device rotation editor (0.4.0 beta 6)

The rotation dialog loads saved shared scene names and each OrbDeck config entry's effective playlist. Editing one device does not change others or the scene draft. Choose a device, add/remove/reorder steps, set integer durations, then Save rotation. Switching devices or closing with unsaved edits requires confirmation. Reload / discard refreshes the snapshot. The admin-only WebSocket save checks the catalog revision and a fingerprint of the target device's playlist, validates with the existing rotation contract, and preserves unrelated config-entry options. Only the selected loaded dispatcher is refreshed. If its playlist changes, its active rotation stops; the current finite widget override may expire normally. Start with the existing HA Scene rotation switch. The native options flow remains supported. Practical validation pending.


## Rotation handoff (0.4.0 beta 7)

The companion prepares all five slot payloads before sending `set_widget_scene` to supported firmware. The firmware validates every slot in a copy of the live widget state, then commits the state and renews the widget override before rendering. Invalid batches leave the previous scene unchanged. The five-panel SPI redraw remains serial. The five-second timeout margin is only a fail-safe; a stalled or disconnected HA still returns to the clock after expiry. Earlier firmware remains usable with sequential updates but can show intermediate mixed frames. Update the firmware via Device Builder and the companion via Marketplace to test the complete fix.


## VFD clock (0.4.0 beta 9)

Update the ESPHome package to beta 10 to access Digital Glow (the unchanged beta 9 VFD renderer) and the new VFD in the native Clock Face select. The procedural cyan-green clock supports the existing brightness, 12/24-hour format and base-clock rotation step. It can also be selected via the native set_scene_override action with `face_name: VFD`. Notification and widget priorities are unchanged. Existing saved clock select indices are preserved. No new companion behavior is required. Beta 11 uses twelve VFD artwork files on complete Device Builder builds. The procedural center panel retains AM/PM in 12-hour mode. The beta 9 appearance was tested on hardware; the revised beta 10 VFD was tested and exhibited staircase edges; beta 11 artwork rendering and build measurements remain pending. Automations explicitly selecting the old VFD by name must select Digital Glow to retain its appearance.


## VFD Matrix (beta 12)

Historical experiment: VFD Matrix was available in beta 12 and 13, but was removed in beta 14 after hardware appearance review. Choose another native Clock Face before updating and replace any rotation steps or automations referencing VFD Matrix. Existing VFD and all other remaining faces retain their indices and artwork.


## Flash reduction (beta 13)

The legacy Nixie Info Orb selection keeps its name and index but now uses the procedural clock instead of upstream JPEG artwork. All four project artwork faces and their settings remain unchanged. This avoids renumbering persisted selections; no migration is required. The tester subsequently rejected VFD Matrix on hardware; beta 14 retains three project artwork faces.


## Remove legacy Nixie menu entry (beta 15)

The native Clock Face now lists Digital, Test Pattern, Nixie HD, Nixie, Digital Glow and VFD. Saved selections migrate to stable render IDs on boot; the removed legacy face defaults to Nixie. Replace any explicit Nixie Info Orb automation value with Nixie. No companion behavior change is required.


## Retro LED (beta 16)

Choose Retro LED in the native Clock Face select or use `face_name: Retro LED` in the temporary scene override action. It retains the existing brightness, time format and base-clock rotation behavior. All previous face IDs remain unchanged; no companion migration is required. Firmware build and physical appearance validation are pending.


## Automatic night mode (beta 17)

Update firmware to expose Night Mode, Night Mode Start, Night Mode End and Night Brightness as native ESPHome entities. Set the time inputs in the device's configured local timezone. The default schedule is 22:00–07:00, 30% and disabled. Saved values take precedence over the default. Wait at least one minute after changing configuration before restarting or removing power. Night brightness caps normal brightness for every scene, rather than replacing the saved Clock Brightness. Change either setting or turn off the switch to adjust nighttime behavior. Night Mode Active and Effective Display Brightness are read-only diagnostics. The schedule runs on the ESP32 without HA after time sync; equal endpoints and unsynchronized time disable the active interval. The companion requires no new behavior.


## Configurable physical buttons (beta 18)

Update firmware to access the six native configuration selects on the ESPHome device. Each button supports a short and long press (800 ms or more), dispatched once on release. The default short actions remain brightness down, next clock face and brightness up; long presses default to None. Assign local clock/brightness/scene-control actions from the native dropdowns. The same binding can be executed in an automation using the native ESPHome action with suffix `press_configured_button`, fields `button_number: 1` (left), `2` (middle) or `3` (right), and `long_press: false` or `true`. Choose the actual device-specific action in HA. The original GPIO binary sensors still expose physical state; remote execution does not synthesize a press. Named widget scenes and rotation remain managed by HA. Clearing a firmware override does not disable a companion rotation. Allow the existing 60-second flash interval before restarting after a binding change. No companion behavior changes.


## Configurable clock colors (beta 19)

The native ESPHome device exposes two virtual RGB lights, Digital Color and Digital Glow Color. Open the light's more-info dialog for the HA color wheel. On enables the custom color and intensity; off restores the original clock palette while preserving the custom setting. These entities are not physical lighting and do not switch off the clock. Clock Brightness and the night limit continue to dim the selected color. No other faces or scene layers are recolored. Changes use the existing 60-second flash interval. No companion behavior change is needed.


## Configurable colon (beta 20)

The native ESPHome configuration select **Clock Colon** offers Blinking, Steady and Off for all clock faces. Blinking is the default; Off hides the dots without hiding supported AM/PM or switching off the backlight. Set it directly or use the standard HA select.select_option action. It persists using the existing 60-second flash interval and works offline. Other scene layers and Test Pattern are not affected. No companion behavior changes.


## Display diagnostics (beta 21)

Clock Face contains Digital, Nixie HD, Nixie, Digital Glow, VFD and Retro LED. Test Pattern is available through the native diagnostic **Display Test** button for 30 seconds, or through the unchanged `set_scene_override` API. A saved Test Pattern base face falls back to Nixie; other faces retain their stable IDs. Replace old selects of Test Pattern with the button or API. The test replaces the current temporary override, respects brightness, returns to the base clock at expiry and may be interrupted by notifications or HA rotation.


## Current weather (0.5.0 beta 3)

Select Weather in either editor and choose a weather.* entity. Current condition, temperature and temperature_unit are read from HA; no provider credentials are configured in OrbDeck. The label defaults to the condition, optional custom label and accent/threshold colors are supported. A custom unit changes the label only. Missing temperatures and unavailable states use the existing no-data/TTL behavior. Older firmware shows a plain sensor value instead of a condition icon. Update both companion and firmware for full rendering. Beta 5 adds Weather period: Current, Today, Tomorrow, and Day after tomorrow. Daily forecasts use the standard weather.get_forecasts action and the selected local HA date. The daily temperature is shown (high if a low is also supplied). Missing days or unsupported daily forecasts show NO DATA. The editor and dispatcher share a ten-minute cache; unsuccessful fetches retry after one minute. Beta 4 firmware already supports the forecast payload; no reflash is required.


## Date (0.5.0 beta 6)

Select Date in either editor. Choose the weekday language (automatic HA language, English, German) and accent. No entity is needed. The day/month and year use the existing sensor layout and HA timezone; updates arrive with the 15-second heartbeat. The widget is HA-driven and becomes stale on connection loss like other widgets; the standalone clock is unchanged. No firmware update is required.


## Calendar (0.5.0 beta 7)

Select Calendar and a calendar.* entity in either editor. The entity's current/next event appears with a title truncated to ten display glyphs, HH:MM or ALL DAY, and DD.MM. Set a fixed display label to hide the event title; the date and time remain visible. Choose an accent color. The configured HA timezone is used for timed starts, and missing data shows NO DATA. No extra provider credentials or firmware update are needed. The widget shows one event as exposed by the source entity, not an agenda or overlapping events list.


## Calendar titles (0.5.0 beta 8)

Leave Custom title (optional) blank to follow the current/next event title, or enter a fixed title of up to ten characters. Longer normalized event titles display nine glyphs and an ellipsis (…); older firmware receives seven glyphs and three dots. Update firmware and companion for the single-glyph ellipsis and matching preview. The calendar time and date layout is unchanged.


## Sensor symbols (0.5.0 beta 9)

In either editor select Sensor, then Symbol. None preserves the original layout. Choose Temperature, Humidity, Power, Battery, Wi-Fi, Computer, Server, 3D printer, Fan, Light, Water or Air quality. The symbol follows the configured accent and numeric color rules. Update companion and firmware for the symbol layout; older firmware falls back to the ordinary sensor display. Other widget types are unaffected.


## Large value (0.5.0 beta 10)

Choose Large value as a widget type and select a source entity, optional unit, decimals and accent or numeric threshold colors. The large value uses the accent color. The fallback label is only visible for stale data or legacy firmware. Update firmware and companion to use the new layout. Saving a scene retains the selected orb in the designer. Humidity and Water symbols have revised shapes.

Beta 11 uses the same droplet for Humidity and Water; only Humidity includes a percent sign. Update companion and firmware for the revised Water symbol.

## Designer validation (0.5.0 beta 12)

When a save error identifies an orb, its settings are selected automatically. A successful save followed by a failed reload reports that distinction. Both editors use bounded configuration validation. Firmware is unchanged.

Beta 13 additionally displays save errors and success directly above the save controls. Orb-specific errors highlight the affected preview and settings panel in red; editing the draft clears the previous message.

## Portable scene files (0.6.0 beta 1)

The designer exports the selected saved scene as a JSON document with format `orbdeck.scene`, version 1, a name and five editor-form slots. Import validates up to 64 KiB through an admin-only WebSocket command using the normal scene validation. It returns a new draft without writing storage; Save scene performs the normal revision check and creates a new ID. Name conflicts receive a numbered suffix. Entity IDs are preserved and should be reviewed before saving in another HA installation. No device credentials, live values, scene IDs or rotation playlists are exported. No firmware changes. The owner confirmed all seven practical acceptance checks on 2026-12-13; detailed host regression output was not supplied.

## Spanning progress (0.6.0 beta 2)

In the designer choose Spanning progress (all 5) and confirm. One source, minimum/maximum, label, accent and threshold rules are shared. The center shows the normalized percentage; each orb represents one fifth of the range. Return to independent mode by choosing another widget type and confirming the reset of the other four draft slots. Save explicitly; existing independent layouts are not changed unless edited and saved. Native options require identical spanning settings across all five slots; use the designer for convenience. Portable scene export/import includes all five configs. Older firmware falls back to ordinary progress on each orb. Owner confirmed all nine practical acceptance checks on 2026-12-13, including synchronized settings, 0/20/50/72/100% rendering, preview/device parity, threshold colors, save/export/import, scene switching, rotation and unavailable entity handling. Firmware compiled and was exercised successfully: flash 1709883/1835008 B (93.2%, 125125 B reported headroom), static DRAM 62204/180736 B (34.4%). Compared with v0.5.0, +632 B flash and +40 B static DRAM. Detailed host regression output and runtime heap measurements were not supplied.

## Multi-Orb Text / Value (0.6.0 beta 3)

Choose Multi-Orb Text with an optional HA entity. Clear the entity to enter static text (one to five characters); longer dynamic states display their first five supported glyphs. Short text is centered. Multi-Orb Value requires a numeric entity; choose decimals and optional threshold colors. Numeric text is right aligned and precision decreases if needed; OVFL indicates overflow, with signs and punctuation consuming individual panels. No unit. Missing data shows NO DATA in the center and blank outer panels. Settings synchronize across all five orbs in the visual designer; the native form requires matching configs (static text is the label). Multi-Orb Progress is the renamed beta 2 widget with identical persisted IDs. No firmware update is needed from beta 2. Host and owner tests pending.

## Multi-Orb Text marquee (0.6.0 beta 4)

Enter up to 32 characters as static text or use an entity state (first 32 supported glyphs). Messages longer than five scroll automatically at two glyphs per second with three spaces between repetitions. Short text remains centered. Update both firmware and companion for marquee support. The device animates locally; HA still supplies updated text on changes and TTL heartbeat. Older firmware displays only the first five glyphs. The browser previews the same sequence locally, not synchronized to device phase. Numeric layouts are unchanged. Owner confirmed beta 4 functionality on 2026-12-13, including long-text export/import after refreshing the cached browser frontend. The initial five-character input limit was resolved by refreshing the frontend; no additional code change was required. The initial host run passed 86 Python tests, JavaScript syntax and both JavaScript test programs, and eight C++ programs; the ninth had a duplicate local variable name corrected in `5861f541778920e2031b4d5e6528019a3e761d2e`. Final host rerun output, firmware build size and runtime heap measurements have not been supplied.

## Multi-Orb Graph (0.6.0 beta 5)

Choose Multi-Orb Graph in the visual designer and confirm use of all five orbs. One numeric entity, history window, scaling, label, unit, decimals and threshold rules are shared. The left-to-right segments span a single Recorder/live history curve; the center displays the current value. Auto scale uses the full history range, not individual panels. Fixed scale uses the configured minimum and maximum. Missing history falls back to the center value; older firmware shows the ordinary center graph. Update both firmware and companion for the five-panel rendering. Existing independent graphs remain unchanged. Export/import and rotation use the existing scene mechanisms. Owner confirmed all eleven practical checklist items on 2026-12-13: widget selection, five-panel Recorder curve, adjacent segment continuity, automatic and fixed scaling, center value/unit, threshold colors, preview/device parity, save/export/import, scene rotation and regression checks of independent graphs and marquee. Detailed final host regression, firmware build size and runtime heap measurements have not been supplied; no-history/unavailable handling and alternate-firmware fallback were not separately confirmed.

## Unified notifications (0.6.0 beta 6)

Configure notifications in Home Assistant automations, not the OrbDeck designer. Use orbdeck.show_notification with the companion device_id, notification_id, content_type (text or scene), optional message/color or scene, duration (0–86400 seconds; 0 until dismissed) and priority (low/normal/high/critical). The native action has a device picker, text/color controls and a live scene dropdown using catalog IDs; use only the fields for the selected content type. Templates can supply rendered values in YAML mode. Same ID replaces and restarts expiry; newest wins ties; hidden timers continue. Up to 16 active IDs per device. orbdeck.dismiss_notification takes device_id and notification_id; orbdeck.dismiss_all_notifications takes device_id. Regular selection and rotation are not modified. Scene notifications refresh every 15 seconds, text marquee runs locally. Notifications are volatile and presentation leases expire within 30 seconds without HA. Local physical dismissal suppresses the current token, not the HA queue. Direct user calls require admin permission. Old show-widget buttons and native text actions are removed; migrate existing automations. Update firmware and companion together. Owner confirmed successful firmware compilation/installation and companion update with the StringRef correction on 2026-12-14, and reported all practical notification tests completed successfully on 2026-12-15. The final host regression output, flash/static RAM figures and runtime heap measurements have not been supplied. Owner reported two non-blocking automation editor presentation issues: after saving, the Widget scene selector displays the raw scene ID instead of the selected scene title; the Message field description lacks a note about HA template support. Address both alongside the next scoped beta, not in a separate release. Preserve stable scene IDs in automation data and verify the saved/reopened selector resolves the title, including scene renames. Verify the Message field explains HA templates (YAML mode). Root cause of the selector presentation issue is not yet verified.

## Text widget (0.6.0 beta 7)

Select Text for any individual orb. Choose an entity to display its state, or clear the source and enter static text (up to 32 characters). Choose text color. Supported glyphs, whitespace normalization, automatic word wrap, up to four lines and circle-aware scaling match the firmware. Longer dynamic states end with an ellipsis; unavailable shows NO DATA. Text widgets work alongside other independent widgets and in rotation/export/import/scene notifications. In the native options form use Label / static text with an empty entity. Firmware and companion updates required for full rendering. The notification Message help includes Jinja2 template support in YAML mode, and the saved-scene selector uses a standard dropdown with unchanged IDs. Owner confirmed successful operation and marked all 14 practical checklist items complete on 2026-12-15, including static/dynamic text, wrapping, color, preview, unavailable state, scene export/import, rotation, scene notifications and both notification UI corrections. Owner-reported firmware build: static DRAM 62772/180736 bytes (34.7%), flash 1715003/1835008 bytes (93.5%, 120005 bytes reported application partition headroom). Detailed final host regression output, runtime heap and scene-rename behavior were not separately supplied. Owner requested a clearer widget-type ordering in the next beta, not a separate release. Group independent widgets logically, keep Disabled easy to find, and keep Multi-Orb types together at the end; consider category headings in the designer and a matching order in the native options form. Preserve all stored kind identifiers, existing scene files, and firmware enum values. Verify selection, save/reopen and import/export after the change.

## Reusable API data sources (v0.6.0 beta 8, owner functional acceptance; outstanding error/header tests)

Open **Data Sources** in the OrbDeck designer. A source is shared across all OrbDeck devices and defines one public HTTP(S) GET endpoint, response format (JSON or UTF-8 plain text), refresh interval and up to 16 output fields. Each field creates a native HA sensor with a stable unique ID; pick that sensor in any compatible existing widget or HA automation. Recorder can record numeric values and provide graph history, subject to your Recorder configuration. Sources and their field definitions are stored separately from scene files; scenes continue to reference ordinary HA entity IDs. No firmware update is needed.

1. Choose New source in the library header, give it a name, enter the URL and select JSON or Plain text in Connection settings. Set an interval from 60 to 86400 seconds.
2. Expand a sensor field with Edit if necessary, name it and select Number or Text. Use **Test API** to discover JSON scalar paths and preview configured field values. Select a discovered field or enter a path such as `current.temperature_2m` or `items[0].count`. Leave the path empty for a scalar root or plain text. Add further fields as needed; all share one request.
3. Save source. Reload the Data Sources view to see the last poll result, current values and actual sensor entity IDs. Pick those sensors in Scenes. Text is limited to 255 HA-state characters; OrbDeck's existing widget glyph limits still apply. JSON numeric fields require actual finite JSON numbers, plain-text numeric fields parse finite numbers. Missing/mismatched values and request failures mark affected sensors unavailable until recovery.
4. Edit or rename a source/field without changing its stable field ID; deleting a field or source removes its sensors and may leave dependent scenes/automations without data. Save is explicit and unsaved changes can be discarded. Sources survive HA restart.

### Test APIs

| Source | URL | JSON path / format | Suggested widget |
|---|---|---|---|
| OrbDeck repository | https://api.github.com/repos/LeDomme/OrbDeck | stargazers_count (Number); name (Text) | Large value, Text |
| Open-Meteo | https://api.open-meteo.com/v1/forecast?latitude=49.29&longitude=8.70&current=temperature_2m,relative_humidity_2m | current.temperature_2m (Number, °C); current.relative_humidity_2m (Number, %) | Sensor, Gauge, Graph |
| JSONPlaceholder | https://jsonplaceholder.typicode.com/users/1 | name; address.city (Text) | Text |
| HTTPBin | https://httpbin.org/robots.txt | Plain text, empty path | Text |
| HTTPBin failure | https://httpbin.org/status/500 | JSON; expected HTTP error | Unavailable |

Public endpoints are examples, not bundled services. Availability, rate limits and response schemas depend on providers. Use appropriate polling intervals (for GitHub at least 300 seconds, weather at least 900 seconds).

### API source limits and safety

Beta 8 supports up to 16 sources and 16 fields per source; one request per source per interval, at most four concurrent requests across polling and explicit tests. Each request has a 10-second total timeout, 256 KiB response limit and UTF-8 JSON/plain-text decoding. Compressed responses are rejected; the request asks for identity encoding. Redirects, proxy settings, local/private/reserved destinations, nonstandard ports and embedded URL credentials are blocked. The connector uses the validated DNS answers for the actual connection, not a second unvalidated DNS resolution. Local network APIs and OAuth/provider-specific flows are intentionally deferred; use native HA integrations/REST sensors for those.

Optional HTTPS headers can be entered as a JSON object (for example `{"Authorization":"Bearer YOUR_TOKEN"}` or `{"X-API-Key":"YOUR_KEY"}`). Saved values are write-only in the admin editor: choose Keep, Replace or Clear. Changing the origin requires clearing or replacing existing headers. Secrets live in HA's private storage (not an encrypted vault); protect backups. No header values or source definitions are embedded in scene exports. Test preview shows only discovered scalar paths/types and explicitly selected values, not the raw response. Known echoed header values are suppressed before and after text or numeric conversion, but **do not map sensitive response fields into sensors**: ordinary HA sensor states may be visible to other users and Recorder. Keep credentials out of URLs. No external API requests originate from the browser or ESP32.

The widget selector is grouped into Values & status, Data visualization, Time & environment and Multi-Orb; Disabled stays first. The native options form uses the same order. Existing widget kind identifiers and firmware enums are unchanged.


### Consistent editor layout (v0.6.0 beta 9, owner accepted)

Scenes, Rotation and Data Sources now share the same card headings, form spacing and bottom-left Save / Reload-discard controls. Validation and request errors are visible directly above the save controls. The scene workflow and underlying data formats are unchanged. Rotation now uses the shared library described below, with the same playlist editing controls.

Data Sources has separate library, connection and sensor-field cards. New source, Duplicate source and Delete source are in the library heading; duplicating creates an unsaved draft with a unique copy name, no copied field IDs and no copied HTTP credentials. Saved sensor fields start collapsed, showing their JSON path, saved sensor value/unit and registered entity ID. Edit expands the field configuration, Collapse closes it, and Add field opens a new field. HTTP headers are in an expandable advanced section. Test API displays selected values and discovered scalar paths in a separate preview card; changes invalidate the old preview. Save source is enabled only for unsaved edits; Reload / discard refreshes saved values or discards edits after confirmation. No source storage, sensor identity, polling or firmware changes.

For outstanding API validation, use a temporary source (not one referenced by your production scenes). With JSON format and a numeric field `id`, save `https://jsonplaceholder.typicode.com/todos/1` and verify the sensor value. Change only the URL to `https://httpbin.org/status/500`, save and reload after polling: the same sensor should become unavailable. Restore the original URL and save; verify the original sensor entity ID and value recover. This checks failure and recovery after correcting the endpoint; automatic recovery on an unchanged endpoint requires a controllable endpoint or a transient provider failure.

For header testing, use the public test endpoint `https://httpbin.org/basic-auth/orbdeck/test`, JSON format, a Text field `user`, and Replace / add headers with `{"Authorization":"Basic b3JiZGVjazp0ZXN0"}` (dummy credentials orbdeck:test, not a real account). Test API should return `orbdeck` for `user` if the provider is available. Save, reopen, confirm Keep saved headers without the credential value, and test again. Clear headers and test for HTTP 401; restore the dummy header or delete the temporary source. Public test endpoints may be unavailable or rate limited. Never use real credentials for these tests.


## Shared rotation library (v0.6.0 beta 10, owner accepted)

Open **Rotation** in the designer. Create a named rotation with New rotation, add and reorder saved scenes or Clock (base face), and set each duration to 5–3600 seconds. Save rotation adds it to the shared library (up to 100 newly created rotations, up to 40 steps each). Names are unique case-insensitively and limited to 40 characters. A minimum of two steps is required to start playback. Duplicate rotation makes an unsaved independent copy. Rename a saved rotation without changing device assignments.

On the HA companion device page, choose a saved rotation or No rotation for each complete five-display OrbDeck. Assignments save immediately and do not start playback. Multiple devices can use the same rotation, but each retains its own enable switch and runtime position. The native HA **Rotation** select on each companion device provides the assignment choice (also usable with select.select_option in automations). The existing **Scene rotation** switch starts/stops playback. Changing the effective playlist or assigning a different effective playlist stops the affected rotation persistently; start it again with its switch. Renaming or assigning an identical effective playlist does not stop it. A changed running playlist clears the old firmware override when the device is reachable; otherwise the existing finite override expires. Notifications retain precedence. Delete rotation is blocked while any configured device, including a disabled one, is assigned to it. Reassign or choose No rotation first (enable a disabled assigned entry before changing its assignment). Deleting a scene removes its steps from all shared rotations; changed effective playlists stop.

On first upgrade, legacy per-device playlists are imported automatically, scene IDs are mapped where needed, and identical ordered playlists are reused. Existing nonempty valid playlists remain assigned to their devices, including disabled devices; empty or invalid playlists become unassigned. Original config-entry playlist options are retained for recovery, and existing enabled preferences are not rewritten during migration. An enabled device resumes from the first step once ready, provided its playlist has at least two valid steps. Back up HA before upgrading and verify the imported playlists and assignments before editing them. The old native per-device playlist configuration form is removed; use the shared Rotation editor instead. No firmware update is needed.

## Designer cleanup (v0.6.0 beta 11)

The beta 11 hybrid Analog clock experiment was built and its appearance reviewed on hardware; it is superseded by the independent Analog Clock widget in beta 12. The complete beta 11 acceptance checklist is carried into beta 12 rather than repeated.

The sidebar panel and its header are now **OrbDeck Designer** (the existing URL and integration/device names are unchanged). The Rotation view manages reusable playlists only. Device assignment controls were removed from the designer; the read-only assignment summary and deletion guard remain. On the HA companion device page, choose a rotation using **Rotation** and start/stop it using **Scene rotation**. Selection alone does not activate playback. Reassign or select No rotation before deleting a playlist; a disabled assigned integration entry must first be enabled to change its assignment. Existing IDs, saved assignments and switch behavior are unchanged. The obsolete designer-only assignment WebSocket command is removed.

## Independent Analog Clock widget (v0.6.0 beta 12, validation pending)

In OrbDeck Designer → Scenes, select an individual orb and choose **Analog Clock** under Time & environment. Choose Home Assistant local time (default) or an IANA time zone such as Europe/Berlin, America/New_York, Asia/Tokyo or Asia/Kathmandu. No source entity is required. Set an optional location label (up to ten supported glyphs), a clock color for the dial and hour/minute hands, and whether to show the red seconds hand. Multiple independent clocks can coexist with other widget types in a scene; rotation, scene notifications and scene export/import use the existing scene mechanisms.

The ESP32 computes hands from its synchronized UTC clock plus an offset supplied by HA. HA resolves each configured zone using zoneinfo, including fractional-hour offsets and daylight-saving transitions, and refreshes the offset on the normal 15-second heartbeat. No per-second HA calls. With the seconds hand disabled, the panel redraws on minute changes rather than every second. Brightness and night limits still apply. The browser preview uses the same procedural geometry and the browser's time-zone data, with its own local system time. Differences in timezone database versions or clock synchronization can affect preview parity. An unsynchronized ESP32 shows NO TIME. When widget data expires (60 seconds without renewal), the clock shows STALE rather than continuing with a possibly outdated zone offset. Older firmware shows UPDATE rather than receiving an unknown widget kind.

The beta 11 hybrid Analog base Clock Face is removed, as agreed with the owner. Its render ID 11 remains retired; a saved selection of that face falls back to Nixie on upgrade. The original six clock faces and preference mappings remain unchanged. No separate Analog Color entity is needed; color is set individually in the designer. Both firmware and HA companion updates are required. Scene files exported by earlier versions remain importable; new files with analog settings require beta 12 or later.

## Calendar and date views (v0.6.0 beta 13, validation pending)

The Calendar widget has a **Calendar view** selector:

- **Next event:** unchanged current/next event from the selected HA calendar entity, with title, local start time or ALL DAY, and date.
- **Countdown:** remaining time to the same event, rounded up to minutes; uses minutes, hours/minutes or days/hours. A current timed event shows NOW; all-day events show TODAY or days until their calendar start date, without shifting the date across time zones. The display updates on the normal HA refresh, not per second.
- **Agenda:** up to two ongoing/upcoming entries, sorted by start time, with compact time/date and title rows and a +N overflow indicator (+99+ means at least 99 more). Today/Tomorrow display local start times or ALL for all-day events; Next 7 days displays dates for events starting on later days. No remaining events shows FREE.
- **Event count:** number of events overlapping the selected entire period, including completed events earlier today, with zero explicitly displayed for a successful empty query.

For Agenda and Event count choose **Calendar period**: Today, Tomorrow, or Next 7 days (today plus six local calendar days). Each uses the selected single calendar entity. Custom title applies to event titles, not count; blank uses the source title. Agenda and count query the native HA calendar.get_events action for the seven-day local window, sharing a five-minute cache per entity across devices and preview, with a four-second timeout, one-minute failure retry and bounded 256-event response. Missing/unavailable or malformed data shows NO DATA, not a misleading zero. Source titles are limited to ten glyphs; event descriptions and locations are not sent to devices or the preview. New or edited events may take up to the cache interval plus provider latency to appear.

The existing Date widget adds **Date view**: Full date or Month overview. The month is Monday-first, with German/English weekday and month abbreviations, current day highlighted and ISO week number below. Beta 14 uses narrower solid calendar digits with visible spacing between adjacent dates, without changing the layout selection or data. It uses HA local date and needs no entity. Month length, first weekday and leap years follow the Gregorian calendar. Month overview and Agenda require beta 13 firmware; older firmware falls back to Full date and Next event respectively (an empty agenda remains FREE). Countdown/count reuse the existing sensor renderer. New scene fields are portable and older scene files remain importable.

The Analog Clock location label is one pixel-font scale step smaller, in both firmware and preview. The dial numerals and hands are unchanged.

On the HA companion device page, **Activate scene** re-applies the currently selected Widget scene, even if its select value did not change. It stops any running rotation (including its stored enable preference), refreshes widget data and requests the indefinite Widgets override. Higher-priority notifications are not dismissed. The existing scene-select behavior is unchanged; Return to clock still returns to the base clock. Use button.press in automations. If the device is unavailable the action fails explicitly.

Multi-Orb Calendar, month event markers and merging multiple calendars remain deferred; no implementation or release commitment for them yet.
