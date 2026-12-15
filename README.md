# OrbDeck

<p align="center">
  <img src="custom_components/orbdeck/brand/logo@2x.png" alt="OrbDeck" width="600">
</p>

<p align="center"><strong>Your data. Your orbs. Your way.</strong></p>

OrbDeck turns the original five-display [Info Orbs](https://github.com/brettdottech/info-orbs) into a local-first clock and customizable Home Assistant dashboard. Keep the original hardware, display your own sensor data, rotate between layouts and show temporary notifications — without a mandatory cloud service or PCB modification.

[![Open OrbDeck in the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=LeDomme&repository=OrbDeck&category=integration)

**Release status:** [v0.5.0 stable](https://github.com/LeDomme/OrbDeck/releases/tag/v0.5.0) is published and adds lossless artwork compression, current weather and daily forecasts, date and calendar widgets, optional sensor symbols, a large-value layout and designer validation improvements. Feature-by-feature owner acceptance on one installation and final host regression, firmware compilation and installation are complete. See [GitHub Releases](https://github.com/LeDomme/OrbDeck/releases) for published versions, [CHANGELOG.md](CHANGELOG.md) and [the roadmap](docs/roadmap.md) for validation details. Extended endurance, blank-device installation, multi-device operation and legacy companion migration are not comprehensively verified.

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Quick start](#quick-start)
- [Clock and physical buttons](#clock-and-physical-buttons)
- [Create widget scenes](#create-widget-scenes)
- [Visual scene editor](#visual-scene-editor)
- [Scene rotation](#scene-rotation)
- [Home Assistant automations](#home-assistant-automations)
- [Updates and troubleshooting](#updates-and-troubleshooting)
- [Development and license](#development-and-license)
- [Report a security issue privately](SECURITY.md)

## Features

| Feature | What you can do |
| --- | --- |
| Clock | Six clock faces, configurable colon, independent Digital/Digital Glow RGB colors, 12/24-hour format |
| Local controls | Three configurable physical buttons with short/long actions (beta 18), persistent clock settings, normal brightness from 10–100% and scheduled night brightness from 1–100% |
| Live widgets | Five independently configured sensor, gauge, progress, status, graph, weather, date, calendar, large-value or Analog Clock widgets |
| Dynamic styles | Up to ten numeric color thresholds or status mappings per widget |
| History | Recorder-backed graphs from 15 minutes to 24 hours, with automatic or fixed scaling |
| Scenes | Shared HA-side library, up to 100 named five-orb layouts; per-device selection and rotation |
| Rotation | Up to 40 ordered clock/widget steps with individual durations and persistent enable state (0.4.0 beta 8) |
| Notifications | Short, prioritized messages that automatically expire |
| Visual editor | Five clickable live display previews, native entity picker, HA color wheel, scene editing and creation (0.3.0) |
| Connectivity | Encrypted native ESPHome API, authenticated OTA, SNTP and HA time synchronization |
| Diagnostics | Display Test, Wi-Fi, uptime, internal heap, redraw duration, effective scene and layer |

Sensor values are normally pushed shortly after a state change. A 500 ms batching window limits repeated writes, and a 15-second heartbeat refreshes widget data. Only the selected layout's entities are monitored. The clock keeps running after time synchronization even if HA or Wi-Fi is temporarily unavailable.

## Requirements

- Original five-display Info Orbs hardware: classic ESP32, five GC9A01 240 × 240 displays, original wiring. The tested board has 4 MB flash. See [hardware details](hardware/README.md).
- A USB data connection for first firmware installation. Back up existing firmware or valuable flash data before replacing it; a blank ESP32 requires no previous firmware.
- ESPHome **2026.11.0**: use the experimental browser-based Device Builder package or Linux/WSL with Python and the pinned `requirements.txt`. Native ESP-IDF is used; no PlatformIO setup is required.
- Wi-Fi and, for the companion integration, Home Assistant **2026.11.0 or later**. Recorder is optional, but recommended for graphs.

The firmware can be used as a standalone clock without installing the companion. Home Assistant is required for automatically binding widgets to its entities, managing named layouts and running rotation.

## Quick start

**Browser-based fresh installation (experimental):** follow the [ESPHome Device Builder guide](docs/device-builder.md#fresh-installation) with a blank compatible ESP32. No previous firmware, fixed IP, manually generated artwork or local Linux/WSL environment is required. Validate, compile the complete factory image and install over USB, then connect to HA. Back up any existing firmware before overwriting it. The optional [migration guide](docs/device-builder.md#existing-orbdeck-migration-optional) explains how to preserve existing credentials and prepared Nixie artwork. The development package prepares the two Nixie artwork styles, VFD and Retro LED automatically during code generation using the four included generated PNG sets. Beta 13 removes the original Info Orbs JPEGs and their build-time download to reduce flash usage. Keep the Device Builder wizard's local Wi-Fi, API encryption and OTA configuration; the new shared core package contains no secrets. The examples use the stable firmware channel; see the update instructions below for an exact release pin. The local build below remains the fallback; its wrapper continues using the same four local secrets.

### 1. Download and configure the firmware

In Linux or WSL:

```bash
git clone https://github.com/LeDomme/OrbDeck.git
cd OrbDeck
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp firmware/secrets.example.yaml firmware/secrets.yaml
```

Open `firmware/secrets.yaml` and replace **all** example values with your own Wi-Fi credentials, native API encryption key and OTA password. Generate an API key with:

```bash
python -c 'import secrets, base64; print(base64.b64encode(secrets.token_bytes(32)).decode())'
```

Keep these credentials private. Never commit your secrets or flash backup. The default device name is `orbdeck-test`, and the default timezone is `Europe/Berlin`. Change them with ESPHome substitutions when needed; give each additional device a unique name and keep that name stable after installation.

### 2. Back up the original firmware

Identify the USB serial port and verify the actual flash size before writing anything. For a confirmed 4 MB ESP32, an example using esptool is:

```bash
esptool --chip esp32 --port /dev/ttyUSB0 flash-id
mkdir -p backups
esptool --chip esp32 --port /dev/ttyUSB0 read-flash 0 0x400000 backups/info-orbs-original.bin
```

Replace the serial port and flash length if needed. Verify the backup size and keep a second copy in a private location. The backup may contain credentials. See the [backup and recovery instructions](docs/development.md#backup-before-any-upload), including Windows/WSL USB alternatives.

### 3. Validate, compile and flash

The basic procedural clock works without downloading any image assets.

```bash
esphome config firmware/orbdeck-test.yaml
esphome compile firmware/orbdeck-test.yaml
esphome run firmware/orbdeck-test.yaml --device /dev/ttyUSB0
```

The first installation must be over USB, not via the original Info Orbs OTA mechanism, because the partition layouts differ. On Windows, the compiled `firmware.factory.bin` can also be installed using ESPHome Web. Use the factory image for the first USB install, not the OTA image.

For project-generated clock artwork, optionally prepare the artwork header locally:

```bash
python -m pip install Pillow
python tools/prepare_nixie_assets.py
esphome -s nixie_assets_header clock_assets_generated.h run firmware/orbdeck-test.yaml --device /dev/ttyUSB0
```

The standalone CLI wrapper retains the procedural baseline unless you opt into automatic artwork (`-s nixie_assets_header clock_assets_auto.h`) or use an existing generated header. Normal Device Builder builds automatically prepare all four artwork styles using the four included PNG sets, without fetching upstream images. See [clock artwork instructions](docs/development.md#clock-preview) and [artwork sources](assets/README.md).

### 4. Connect the ESPHome device to Home Assistant

1. Open **Settings → Devices & services → Add integration → ESPHome**.
2. Enter the device's hostname or IP address and its API encryption key if requested.
3. Confirm that Clock Face, Clock Format, Clock Brightness and the other native device entities appear.
4. Check **Developer tools → Actions** for the `esphome.orbdeck_test_...` actions.

Use the actual device name if you changed the default. If mDNS is unavailable, use the IP address.

### 5. Install the OrbDeck companion

1. Open the Marketplace badge above, or go to **Settings → Marketplace → Add from link** and enter `https://github.com/LeDomme/OrbDeck`. Select Integration if prompted.
2. Install the latest published compatible stable release. Use v0.5.0 or later for the new widget types.
3. Restart Home Assistant Core.
4. Go to **Settings → Devices & services → Add integration → OrbDeck**.
5. Select the detected ESPHome action prefix (normally `orbdeck_test`).
6. Open **Configure → Edit scene → Default**, configure your first orb, save, then select the saved **Widget scene**, or use **OrbDeck: Show notification** to display it temporarily.

The companion reuses the native ESPHome connection. Starting with beta 3, its five entities belong to an OrbDeck-owned device entry, with a link to the existing ESPHome device when its identity is verified. HA 2026.11 scopes devices to their owning config entry; the two integration entries remain separate. The OrbDeck device is available even when native discovery is late. Reload the companion after ESPHome connects to establish a missing link. No additional broker, cloud account or device encryption key is needed. If Marketplace installation is unavailable, see [manual installation](docs/home-assistant.md#manual-installation-fallback).

## Clock and physical buttons

The persistent base face is the view shown when no temporary override or notification is active.

| Clock Face | Appearance |
| --- | --- |
| Nixie | Soft-glow Nixie design |
| Nixie HD | Detailed mesh design |
| Digital | Seven-segment clock with optional custom RGB color (beta 19) |
| Digital Glow | Original beta 9 cyan-green beveled digital clock with optional custom RGB color (beta 19) |
| VFD | Reflection-free, borderless cyan phosphor artwork with soft glow and antialiased electrodes (beta 11) |
| Retro LED | Red seven-segment radio-clock artwork with dim inactive segments and subtle bloom (beta 16) |

Choose a face through the native ESPHome **Clock Face** select. Use **Clock Format** for 24h or 12h and **Clock Brightness** for 10–100% in ten-percent steps. Digital, Digital Glow, VFD and Retro LED show AM/PM in 12-hour mode; the Nixie faces do not. VFD and Retro LED use the artwork for digits and 24-hour colon, with procedural special glyphs and AM/PM. Brightness scales pixel colors rather than the physical backlight.

### Display test

Press **Display Test** in the ESPHome device's Diagnostic section to show five colored panels with one to five dots for 30 seconds. The test uses the existing temporary override layer, replaces any active override, respects current display brightness and returns to the saved clock when it expires. **Return to Default** cancels it early. Notifications retain priority and HA rotation can replace the override; stop rotation first for an uninterrupted diagnostic. The six clock faces remain in the regular menu and button navigation. A previously saved Test Pattern base selection falls back to Nixie. Other saved faces retain their identities. Existing `set_scene_override` calls naming Test Pattern still work, but automations using `select.select_option` with that value must use the diagnostic button or override action instead.

For upgrades from older betas: removed Nixie Info Orb and VFD Matrix selections fall back to Nixie. The beta 9 VFD was renamed Digital Glow; use Digital Glow in older automations to retain that appearance.

### Clock colon

Use the native ESPHome **Clock Colon** configuration select to choose **Blinking** (default, one second on and one second dim), **Steady** (always lit), or **Off** (no colon, including inactive dots). It applies to all six clock faces, including the artwork-based faces; supported 12-hour AM/PM indicators remain visible even with Off. Test Pattern, widget scenes and notifications are unaffected. Before time synchronization, Blinking and Steady retain the existing unlit colon and dash display; Off hides the colon. The setting is evaluated locally and saved using the existing 60-second preference flush interval. No additional artwork is required. Steady and Off avoid periodic center-panel redraws when the displayed content does not change.

### Clock colors

Two native virtual RGB light entities, **Digital Color** and **Digital Glow Color**, provide independent Home Assistant color wheels. They control rendering only, not a physical light or backlight. Both start off with the exact original palettes. Turn one on and choose a color to customize that face; turn it off to restore its original palette without losing your chosen RGB setting. The entity's brightness slider adjusts the custom color intensity; Clock Brightness and the nighttime limit still scale the entire display. Digits, colon, AM/PM and inactive segments use the corresponding palette; Digital Glow keeps its layered bar geometry. Nixie HD, Nixie, VFD, Retro LED, Test Pattern, notifications and widgets are unaffected. Changes to the inactive face do not force a redraw. The light states and colors use the existing 60-second preference flush interval and continue to work offline.

### Configurable physical buttons

| Physical button | Default short press | Default long press |
| --- | --- | --- |
| Left | Decrease brightness by 10% | None |
| Middle | Next clock face | None |
| Right | Increase brightness by 10% | None |

Use the six native configuration selects **Left/Middle/Right Button Short Press** and **Left/Middle/Right Button Long Press** to assign each action independently. Available actions: None, Decrease/Increase Brightness, Next/Previous Clock Face, Toggle Night Mode, Return to Default, Dismiss Notification, Redraw Displays, Toggle Clock Format and Clear Scene Override. A debounced press of at least 800 ms is long; both types execute exactly once on release. There is no auto-repeat. Brightness actions change the normal setting; the active night limit remains in effect. The original raw button binary sensors remain available for HA automations.

All configured actions execute locally. The native API action `press_configured_button` accepts `button_number` (1=left, 2=middle, 3=right) and `long_press` (boolean) to execute the same binding remotely without synthesizing GPIO state. Return to Default clears the local base override and suppresses the current notification presentation; Clear Scene Override clears only the override, and Dismiss Notification suppresses the current presentation token. Use the HA notification actions to remove queue entries. These firmware actions do not stop the HA companion's rotation scheduler; a later rotation step may restore the widget scene. Use the companion rotation switch to stop it. Named HA scenes are not stored on the ESP32 and are not directly selectable by these local bindings. Configuration uses the existing 60-second preference flush interval.

Clock settings are persisted with a one-minute flash write interval. SNTP and the HA native API synchronize the same system clock. Dashes appear until the first valid time. **Redraw Displays** forces a redraw; **Effective Scene** and **Scene Layer** report the firmware's actual display state.

### Automatic night mode

Night mode is optional and runs on the ESP32 using its existing local time. No companion integration or HA automation is needed after time synchronization.

| Native ESPHome entity | Purpose | Default |
| --- | --- | --- |
| Night Mode | Enable the schedule | Off |
| Night Mode Start | Start time (inclusive) | 22:00 |
| Night Mode End | End time (exclusive) | 07:00 |
| Night Brightness | Maximum nighttime software brightness (1–100%) | 30% |
| Night Mode Active | Read-only schedule status | Off |
| Effective Display Brightness | Read-only brightness currently used by the renderer | Normal brightness |

The schedule supports midnight crossing and follows the configured device timezone, including local daylight-saving time. Identical start/end times disable the schedule; if the clock has not synchronized, normal brightness is used. When active, the lower of Clock Brightness and Night Brightness applies to all five displays, including widgets, notifications and Test Pattern. The normal setting is never overwritten by the schedule. The brightness buttons and Clock Brightness continue to change the normal setting; increases above the night limit become visible after night mode ends. To brighten the display at night, adjust Night Brightness or disable Night Mode. Configuration is persisted with the existing one-minute flash write interval; allow up to a minute for a change to reach flash before restarting or removing power. The 30% initial value only applies when no saved preference exists. After time sync the current interval is evaluated again. No physical backlight control is available, so even 1% scales pixels rather than switching off the backlight.

## Create widget scenes

**Designer validation (0.5.0 beta 12/13):** Saving with an invalid orb configuration selects the affected orb and displays its error directly above the save controls as well as at the top. The affected preview orb and its settings panel receive a red outline. Save success is also shown next to the controls. Editing clears the previous save feedback. A failed reload after a successful save is reported separately. Scene editing is temporarily locked while saving, importing, deleting or reloading a scene, so edits cannot be lost while the server is responding. Both configuration paths validate entity IDs, bounded text, history settings and rule types. No firmware update is needed.

**Large value (0.5.0 beta 10):** Choose Large value for a minimal sensor display with an enlarged value in the selected accent/threshold color and an optional unit. The label is normally hidden, but appears when data is stale or on older firmware. The value is circle-fitted and automatically scales to its length. Update both firmware and companion for this layout. Saving a scene in the designer now retains the selected orb. Humidity uses a droplet with a percent sign. Beta 11 uses the same droplet centered without the percent sign for Water.

**Sensor symbols (0.5.0 beta 9):** Select Sensor and optionally choose Symbol. Available symbols are Temperature, Humidity, Power, Battery, Wi-Fi, Computer, Server, 3D printer, Fan, Light, Water and Air quality. The symbol uses the configured accent and numeric threshold colors; the label, value and unit remain visible in a compact layout. None retains the original sensor layout. Update firmware and companion for symbols; older firmware shows the original sensor layout. Other widget types are unchanged.

**Calendar (0.5.0 beta 7/8, Next event view):** Choose Calendar and a `calendar.*` entity. The panel displays the single current or next event reported by that HA entity: title (up to ten display glyphs; long titles end in …), local start time (`HH:MM`) or ALL DAY, and local start date (`DD.MM.`). Optionally enter a Custom title instead of the event title (up to ten glyphs) and choose an accent color. Leave the field blank for automatic event titles. No additional calendar queries or credentials are required. Beta 8 firmware supports a single-cell ellipsis; older firmware receives a compatible three-dot abbreviation. Missing or unavailable event data shows NO DATA. This original Next event view is limited by the source calendar entity. Beta 13 adds Countdown, Agenda and Event count as described below.

**Date (0.5.0 beta 6):** Choose Date as the widget type; no source entity or template sensor is necessary. It shows the weekday, day/month (`DD.MM.`) and year in three text rows, using Home Assistant's local date and timezone. The weekday language can follow Home Assistant (German or English fallback), or be explicitly German or English. Choose an accent color for the weekday. It updates via the existing 15-second heartbeat and uses the existing sensor layout, including the usual stale-data behavior during HA outages. No firmware update is needed.

**Weather (0.5.0 beta 3–5):** Choose Weather as the widget type and select a `weather.*` entity. The panel shows its current condition as a procedural icon and default label, plus temperature and unit with a separate lower text band (beta 4 adds six pixels of vertical spacing). Set a custom label, decimals and accent or numeric threshold colors if desired. Auto unit uses the weather entity's temperature unit; custom units do not convert the number. Update both firmware and companion for icons; older firmware falls back to a plain sensor display. Beta 5 adds a Weather period selection: Current, Today, Tomorrow, or Day after tomorrow. Forecast panels use the daily forecast condition and temperature (the daily high when the provider also supplies a low). Default labels are TODAY, TOMORROW and DAY +2. The selected weather entity must support daily forecasts. Missing days show NO DATA instead of current conditions. Forecasts are cached for ten minutes in HA; the editor uses the same cache and refreshes its preview every minute. No new firmware is needed when beta 4 is installed. No new weather service or credentials are required.

Open the OrbDeck companion under **Settings → Devices & services → OrbDeck → Configure**. The scene management menu lets you edit, create, duplicate or delete a layout. Start with **Default**, or create a scene named Office, Energy or 3D Printing.

Expand any of the five orb sections. Orbs are numbered 1–5 from left to right. Choose a widget type, an HA entity and its appearance, then save the scene. Disabled slots default to NO DATA. With beta 5 firmware, choose black, NO DATA, DISABLED, or a custom text of up to eight glyphs per disabled slot. Black blanks the pixels; the physical backlight remains on. An expired empty-display update falls back to NO DATA. Older firmware always uses NO DATA.

| Widget type | Use | Example |
| --- | --- | --- |
| Sensor | Current numeric or text value | Room temperature |
| Gauge | Circular percentage indicator | CO₂, 0–2000 ppm |
| Progress | Horizontal progress bar | Print progress, 0–100% |
| Status | Colored state text and dot | Server online/offline |
| Graph | Current value and history curve | Computer power consumption |

Each active widget supports an optional label (10 glyphs), unit (7 glyphs) and an accent color using HA's RGB selector. The six previous named colors remain compatible; arbitrary RGB values require the beta 5 firmware (older firmware uses the nearest named color). The panel renders RGB565 at its configured brightness. Leave the label/unit blank to use HA entity metadata. Numeric values support 0–4 decimal places and are fitted within eight display glyphs. Gauge and progress require a valid minimum/maximum; their indicators are normalized to 0–100%.

### Dynamic colors and status text

For a CO₂ widget, choose a green base color and add thresholds:

| Raw value | Color |
| --- | --- |
| Below 1000 ppm | Green (base) |
| 1000 ppm or more | Amber |
| 1500 ppm or more | Red |

The highest matching threshold wins. Thresholds apply to the unrounded entity value, not gauge percentage. Each widget supports up to ten unique thresholds.

For a status widget, add mappings from the raw HA state:

| State | Display text | Color |
| --- | --- | --- |
| on | ONLINE | Green |
| off | OFFLINE | Red |

Mappings are case-insensitive, and unmatched states use the base color. Use the actual raw HA state, not its translated UI label. Unknown/unavailable values are not automatically treated as offline. Missing data stops TTL renewal, and stale values display `--` / `STALE`.

### Graphs

Choose Graph and a numeric entity. Select a history period of 15, 30, 60, 180, 360, 720 or 1440 minutes. Automatic scaling fits the recorded values; disable it to use your chosen minimum/maximum. Recorder supplies up to 32 history points. If usable history is unavailable, recent live RAM samples are used instead; a single observation is shown as a sensor until a curve can be drawn.

### Display a scene

Use the companion's **Widget scene** select to show a named layout until cleared. Alternatively, the following companion buttons act on the currently selected layout:

| Button | Action |
| --- | --- |
| Show notification (native HA action) | Temporarily display text or any saved scene without stopping rotation |
| Return to clock | Clear the widget override and stop rotation |

Version 0.4.0 introduces a shared HA scene catalog (up to 100 newly created scenes; imports are never truncated). Existing layouts from all companion entries, including disabled entries, are imported once; identical layouts are reused and conflicting names receive a suffix. Legacy options are retained for recovery. Back up HA and keep old entries until you have verified the imported layouts and device rotations. If an old entry was deleted before migration, restore its data from a backup first. Every device selects scenes and, from v0.6.0 beta 10, assigns a named shared rotation independently. Scene names must be unique (case-insensitive), 1–40 characters. The last scene cannot be deleted. Existing single-layout settings are migrated to Default automatically. The selected layout is restored after HA restart, but it does not automatically override the clock.

## Visual scene editor

**Multi-Orb Progress (v0.6.0 beta 2, owner accepted; renamed in beta 3):** Choose Multi-Orb Progress in any orb's Widget type selector and confirm replacing the five draft slots. Select one numeric HA entity, minimum/maximum, optional label, accent color and thresholds. All five orbs share the settings; the center displays the normalized percentage, and the five bar segments fill left to right. Switching back to an independent widget resets the other four draft slots to Disabled after confirmation. Nothing is persisted until Save scene. Use the designer for coordinated settings; the native form requires identical settings in all five slots. Update firmware and companion for the spanning layout; older firmware displays ordinary progress widgets. No existing independent scene is changed automatically.

**Text (v0.6.0 beta 7, owner accepted):** Choose Text for one orb, optionally select an HA entity or leave the entity empty and enter up to 32 static characters. Text uses the existing uppercase pixel font and a single RGB color; no label, numeric formatting or unit is shown. Whitespace is collapsed, text automatically wraps across up to four lines and scales to fit within the round panel. Normal words of up to ten glyphs remain intact; longer words may wrap within the word. Longer entity states are shortened to 32 glyphs with an ellipsis. Missing or unavailable states show NO DATA; if updates stop, the text expires to STALE. The browser matches firmware layout. The same saved Text widget works in ordinary scenes, rotation and scene notifications. In the native options form, enter static text in Label / static text. Older firmware uses a shortened regular Large value or Sensor widget. Update firmware and companion together for multiline rendering.

**Multi-Orb Text / Value (v0.6.0 beta 3; marquee added in beta 4, owner accepted):** Choose Multi-Orb Text for a static message of one to 32 characters (leave the source entity empty) or up to 32 supported glyphs of an HA entity state. Short text is centered; spaces and unused panels are black. Longer text advances one glyph every 500 ms with a three-space gap, looping locally on the ESP32. Firmware beta 4 is required for scrolling; older firmware displays the first five glyphs. Multi-Orb Value uses a numeric HA entity, configurable decimals (reduced to fit five glyphs), right alignment and optional threshold colors. Values that cannot fit display OVFL rather than silently dropping digits. The decimal point and minus sign each occupy a panel; no unit is shown. Unknown/unavailable source shows NO DATA on the center panel. Both types share settings across all five orbs. Short text and numbers reuse Large value and blank firmware actions; scrolling uses the beta 4 marquee action. In the native form all five configs must match; for static text enter the message in the label field with no entity. The visual designer synchronizes these settings automatically. Export/import retains the format version and stable kind IDs; older companions do not support the new kinds.

**Multi-Orb Graph (v0.6.0 beta 5, owner accepted):** Choose Multi-Orb Graph and confirm the coordinated five-orb layout. Select a numeric HA entity, history window (15 minutes to 24 hours), automatic or fixed scale, optional label/unit and decimal places, accent color and thresholds. The five panels show consecutive equal-time segments of one shared normalized curve, oldest on the left and newest on the right, with matching adjacent endpoint heights; the physical gaps remain visible. The center shows the current value and unit. HA uses one Recorder query/cache per scene refresh and the existing live sample fallback; when fewer than two observations exist, the center shows the current value and the other panels are black. Older firmware displays an ordinary graph in the center. Update firmware and companion for all five segments. Existing independent Graph widgets remain unchanged.

**Scene files (v0.6.0 beta 1, owner accepted):** Export scene downloads the selected saved five-orb layout as a versioned JSON file (not unsaved edits). Import scene validates a file up to 64 KiB and opens a new unsaved draft; review the entity IDs and use Save scene to add it. Conflicting names receive a numbered suffix. Existing scenes, IDs and rotation playlists are not overwritten or imported. The file contains scene configuration and entity IDs, not device credentials or live values; review it before sharing.

> Requires v0.3.0-beta.1 or later. This is an experimental alternative to the native scene forms.

After installing the beta and restarting HA, administrators should see **OrbDeck Designer** in the sidebar. Beta 2 fixes an HTML element property collision that could prevent rendering. The integration gear opens native scene management instead of redirecting to the panel.

1. Select an existing scene from the shared library, or choose **New scene** / **Duplicate scene**. No device selection is required. Scene selection and scene name appear side by side on larger screens and stack on narrow screens (0.4.0 beta 2).
2. Click one of the five live preview orbs.
3. Edit the widget type and source using Home Assistant’s native entity selector (optionally filter to numeric sources). The scene name belongs to the separate Scene section. Choose a display label, accent color using the in-editor HA light color wheel, unit mode, precision, range, history or rules. Disabled slots have a separate empty display setting. Unit mode supports automatic entity metadata, grouped presets and custom text. Decimal places are selected using five adjacent buttons (0–4).
4. Check the preview and click **Save scene**. Changes are validated and saved in the same scene configuration as the native forms.

Disabled, missing-entity and no-data slots are distinguished in the editor preview. Preset/custom units change display text only, not the numeric value or its physical unit. Choose the correct unit in HA if conversion is required. The sidebar uses the locally registered monochrome OrbDeck mark. Click a color swatch to open the HA light-style color wheel, choose hue/saturation, adjust color brightness, type an exact HEX value or select a preset. Apply accepts the draft color; Cancel restores it. This works for base colors, thresholds and status mappings. If HA cannot load its wheel, HEX and presets still work without an operating-system picker. Native options forms retain HA's standard RGB selector. Preview changes remain in the browser until saving. Saving refreshes the shared layouts on loaded devices without reloading their integrations. A changed rotation playlist stops the affected rotation. A configuration revision check prevents overwriting a scene changed elsewhere. Beta 3 renders the firmware's 5×7 bitmap font, circle-aware text bands, integer widget geometry and RGB565 colors at full brightness on a logical 240×240 canvas. Beta 4 loads up to 32 Recorder samples using the same query and selected time window as the device dispatcher, refreshing every minute for windows up to one hour or every five minutes for longer windows. If history is unavailable, the preview uses recent browser samples; missing draft data shows NO DATA. The graph source is shown below the previews. Auto scale fits the observed range; disable it to use the configured minimum and maximum. Independently refreshed device and preview histories may differ slightly. Display scaling and physical panel color response can differ from the browser. Beta 5 adds Delete scene beside New scene and Duplicate scene. Deletion requires confirmation and affects the shared catalog across all OrbDeck devices; at least one scene must remain. Devices selecting a deleted scene fall back to a remaining scene, and rotation steps referencing the deleted scene are ignored. Affected active rotations stop when their effective playlist changes. Beta 7 separates the designer into Scenes and Rotation views using a top navigation menu. The native configuration menu remains available. The regular HA scene select is still used to activate a saved layout.

## Scene rotation

In **OrbDeck Designer**, select **Rotation**, create or choose a saved playlist, and add at least two entries. Choose a saved widget scene or **Clock (base face)** and a duration in seconds for each step. Use the up/down arrows to reorder, or Remove to delete a step. Save rotation separately from scene edits. Select the saved rotation on the HA OrbDeck companion device page using its **Rotation** select, then enable **Scene rotation**.

For example:

| Step | Layout | Duration |
| --- | --- | ---: |
| 1 | Clock (base face) | 120 s |
| 2 | Office | 30 s |
| 3 | Energy | 20 s |
| 4 | Clock (base face) | 60 s |
| 5 | 3D Printing | 30 s |

Repeat entries as desired. Up to 40 steps are supported, each lasting 5–3600 seconds. Enable the companion's **Scene rotation** switch to start; the playlist repeats automatically. Its attributes report the current step, position and total steps.

Turning the switch off returns to the base clock. Manually selecting a scene or pressing a companion show/return button stops rotation. From beta 8, the playlist and the switch's enabled state survive HA restart and integration reload. An enabled rotation starts again at its first step once ESPHome is ready (checked on the 15-second heartbeat); an off rotation stays off. The switch reports `rotation_pending` while waiting. Enable the switch once after upgrading from earlier versions, which did not persist its state. Manual cancellation or a changed playlist disables rotation persistently. An action failure during an already-running rotation stops it; startup restoration failures are retried. Beta 7 firmware supports committing all five widgets and the scene override in a single action; the configured playlist duration remains unchanged, with a five-second firmware fail-safe handoff margin. If HA stops, the finite widget override expires on the ESP32 and the clock returns independently. Update both the companion and firmware to use atomic rotation transitions; older firmware uses the sequential fallback. Notifications can temporarily cover any rotation step; the playlist timer continues.

## Home Assistant automations

Use the entity picker in an automation to select your actual companion entities. Entity IDs vary with the installed device and HA registry. The examples below use **illustrative entity IDs**: replace them with yours.

### Show a named scene

```yaml
action: select.select_option
target:
  entity_id: select.orbdeck_orbdeck_test_widget_scene
data:
  option: Energy
```

### Start rotation

```yaml
action: switch.turn_on
target:
  entity_id: switch.orbdeck_orbdeck_test_scene_rotation
```

Use `switch.turn_off` to stop it. To temporarily display a saved layout without stopping rotation, use the unified notification action below.

### Unified notifications (0.6.0 beta 6, owner accepted with firmware follow-up)

Use the native Home Assistant automation action **OrbDeck: Show notification** (or Developer tools → Actions). Select your OrbDeck companion device and a notification ID. Choose Text message or Widget scene, then fill the relevant optional fields. Text supports 1–32 characters, centered up to five and scrolling beyond five; choose RGB color. Scene selection lists the shared saved layouts by name and stores stable scene IDs. No notification configuration lives in the OrbDeck editor. YAML/templates can supply the same fields.

```yaml
action: orbdeck.show_notification
data:
  device_id: YOUR_ORBDECK_COMPANION_DEVICE_ID
  notification_id: printer_finished
  content_type: text
  message: "DRUCK FERTIG"
  color: [103, 232, 120]
  duration: 60
  priority: normal
```

For a widget notification use `content_type: scene` and `scene: Energy` (or its stable scene ID), omit message/color. Duration is 0–86400 seconds; 0 stays until dismissed or HA restarts. IDs are per-device, 1–64 ASCII letters/digits/dot/underscore/hyphen. The same ID replaces its content and timer. The queue holds up to 16 IDs; priority is low, normal, high, critical; newest wins ties. Timers continue while hidden. Dismiss one ID with `orbdeck.dismiss_notification` (device_id, notification_id), or all with `orbdeck.dismiss_all_notifications` (device_id). The regular selection and rotation are not stopped or modified; the current normal presentation returns after the last notification. Active scene notifications update on the 15-second heartbeat; no history is stored on the device. All notification state is volatile; a device lease expires within 30 seconds if HA stops renewing it. A physical Dismiss Notification button hides the current presentation token locally, without removing HA queue entries.

Update the companion to beta 6 and use firmware revision `bc154e54c76202992550c152648a3f80215c1209` or later for the StringRef build correction. The owner confirmed successful installation and notification testing. Beta 7 switches the scene selector to the standard dropdown (stored IDs unchanged) and documents template support in the Message field; the owner confirmed both notification UI corrections during beta 7 testing. The previous beta Show widgets buttons and ESPHome show_notification/dismiss_notification actions are removed; replace automations with the three native OrbDeck actions. The base-scene and rotation controls remain separate.

### Temporarily change the clock face

```yaml
action: esphome.orbdeck_test_set_scene_override
data:
  face_name: Digital
  timeout_s: 30
```

Allowed face names are the Clock Face options supported by your installed firmware, Widgets, and Test Pattern (diagnostic override). A timeout of zero means until cleared or rebooted; otherwise 1–86400 seconds. Native low-level actions do not coordinate with the companion's rotation switch, so stop rotation first if you need exclusive manual control.

| Native action/control | Purpose |
| --- | --- |
| `clear_scene_override` | Clear the override only |
| `set_notification_scene` / `clear_notification_scene` | Internal HA notification presentation transport; use the OrbDeck actions in automations |
| Return to Default (firmware button) | Clear the local base override and suppress the current notification presentation |
| `set_widget` | Push a basic widget directly |
| `set_widget_style` | Push a sensor, gauge, progress or status widget |
| `set_graph_widget` | Push a graph with 2–32 normalized samples |
| `clear_widget` | Clear a slot |
| `set_empty_widget` | Set a volatile blank/default/disabled/custom display with TTL (beta 5 firmware) |

Native action names use the `esphome.orbdeck_test_` prefix for the default device. Direct widget API examples, field limits and TTL behavior are in the [firmware development guide](docs/development.md#five-slot-widgets-preview). Normal HA users do not need to call the low-level widget actions; the companion handles entity bindings and updates.

## Updates and troubleshooting

### Update the companion

Use Marketplace to install a newer version, then restart Home Assistant Core. Updating the companion alone does not require flashing the ESP32. Shared scene changes update loaded dispatchers. Designer playlist changes refresh affected devices without reloading them; native options changes may reload the affected integration. Releases are listed on the [GitHub Releases page](https://github.com/LeDomme/OrbDeck/releases); see [CHANGELOG.md](CHANGELOG.md) for changes and beta status.

### Update the firmware

If you use [Device Builder](docs/device-builder.md), choose the **stable channel** once instead of changing the version for each stable update.

```yaml
packages:
  orbdeck:
    url: https://github.com/LeDomme/OrbDeck
    ref: stable
    files:
      - firmware/orbdeck-core.yaml
    refresh: 1d
```

1. Back up your HA configuration and keep your device name, Wi-Fi, API and OTA settings unchanged.
2. On a stable installation, replace the existing OrbDeck package block with the block above and save. The channel currently contains v0.5.0. If you already run a newer beta, keep its existing reference until a stable release at least as new has been approved.
3. When a new stable release is announced, validate and compile, check the firmware size and install through Device Builder. The package refresh setting controls cached source refresh; it does not flash devices automatically or guarantee an update notification.
4. Install the matching stable OrbDeck companion release in HA and restart HA when updating the integration. Companion-only updates do not need a firmware flash.

Use a release tag such as `v0.5.0` or its exact commit instead of `stable` when you need a reproducible build. See [update channels and rollback](docs/device-builder.md#future-updates). Keep a custom artwork override only when intended. The local build below remains an alternative.

From the repository in Linux/WSL, activate the virtual environment, pull the desired firmware revision, and use authenticated OTA after the first USB installation:

```bash
source .venv/bin/activate
git pull
esphome run firmware/orbdeck-test.yaml --device DEVICE_IP
```

Replace `DEVICE_IP` with the actual address. Keep the same device name, secrets and build substitutions. If you use photographic Nixie assets, include `-s nixie_assets_header clock_assets_generated.h` as before; regenerate the header when the assets or generator change. Back up your local files before updating. There is no need to reflash for HA-only changes.

### Common problems

| Problem | What to check |
| --- | --- |
| OrbDeck integration cannot find a device | ESPHome connection, current widget firmware and registered native actions |
| Clock shows dashes | First SNTP or HA time synchronization; timezone and connectivity |
| Widgets show NO DATA | Slot configuration, selected scene and entity availability |
| Widgets show STALE | HA connection, entity state and data delivery; TTL is 60 seconds with the companion |
| Graph has no curve | Recorder availability, selected window, numeric entity and enough known samples |
| Nixie faces look identical | Check the package revision and remove any procedural stub override; compile a complete automatic-artwork package |
| OTA fails | Device IP, credentials, Wi-Fi signal and ESPHome logs |
| Display glitches | Original wiring, correct board, conservative SPI speed (10 MHz fallback) |
| Editor missing or blank | Install beta 2 or later, restart HA Core, use an administrator account and hard-refresh the browser; the gear remains the native fallback |
| RGB colors or empty displays not reflected on hardware | Update the firmware as well as the companion; older firmware uses the legacy palette and NO DATA |
| Companion entities not attached to device | Install beta 3 or later and reload OrbDeck; the five entities share a stable OrbDeck device identifier. Connect ESPHome and reload to establish a missing native-device link. |
| Save reports a conflict | Reload the editor and reapply your changes; configuration changed elsewhere |
| Rotation does not resume after restart | Install beta 8 or later, enable the switch once, verify at least two playlist steps and wait for ESPHome to connect; check the `rotation_pending` attribute and HA logs |

Native diagnostic entities include **Free Internal Heap**, **Minimum Free Internal Heap**, **Largest Free Internal Block**, **Full Redraw Duration**, **WiFi Signal** and **Uptime**. The [development guide](docs/development.md) explains hardware diagnostics and recovery. The [companion guide](docs/home-assistant.md) contains implementation details, Recorder behavior and limitations.

## Development and license

- [Development and flashing](docs/development.md)
- [Home Assistant companion guide](docs/home-assistant.md)
- [Hardware profile](hardware/README.md)
- [Architecture](docs/architecture.md)
- [Roadmap](docs/roadmap.md)
- [Changelog](CHANGELOG.md)
- [Contributor instructions](AGENTS.md)

Run the companion's host-side unit tests without a running Home Assistant installation:

```bash
python3 -m unittest discover -s tests -p 'test_ha_*.py'
node --check custom_components/orbdeck/frontend/editor.js
node tests/test_frontend_preview.cjs
node tests/test_frontend_colors.cjs
```

The second command requires Node.js and applies to the visual editor beta. Firmware validation uses the pinned ESPHome version; CI is manual. Hardware and browser tests are tracked separately.

OrbDeck is an independent community project, not affiliated with or endorsed by the original authors or Home Assistant. Original hardware design by Brett / brettdottech and Info Orbs contributors. Unmodified upstream hardware sources are retained under [hardware/info-orbs](hardware/info-orbs), with their exact revision documented in the [hardware profile](hardware/README.md).

Distributed under [AGPL-3.0](LICENSE). Upstream copyright and license notices remain intact. Original clock graphics and third-party fonts are not redistributed without separate provenance review.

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
