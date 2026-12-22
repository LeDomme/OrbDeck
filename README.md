# OrbDeck

<p align="center">
  <img src="custom_components/orbdeck/brand/logo@2x.png" alt="OrbDeck" width="600">
</p>

<p align="center"><strong>Your data. Your orbs. Your way.</strong></p>

OrbDeck turns the original five-display [Info Orbs](https://github.com/brettdottech/info-orbs) into a customizable clock and Home Assistant dashboard. Show your room temperature, energy use, printing progress, upcoming appointments or a message on five round displays. It works locally, with no mandatory cloud service or PCB modification.

[![Open OrbDeck in the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=LeDomme&repository=OrbDeck&category=integration)

> **Version:** This guide covers the v1.0.0-rc.1 release candidate. Install the matching companion after the prerelease is published. Existing v1.0.0-beta.13 firmware remains compatible: the release-candidate changes are companion and validation hardening only. The published stable companion remains v0.6.1 and stable firmware v0.6.0; see the [published releases](https://github.com/LeDomme/OrbDeck/releases) and [version-specific v0.6.1 guide](https://github.com/LeDomme/OrbDeck/tree/v0.6.1). Do not switch a beta/RC device to the older stable branch until the new stable release is approved.

## Features

- Six clock styles: Digital, Digital Glow, Nixie, Nixie HD, VFD and Retro LED.
- Five individually configurable displays, or one large layout across all five.
- Live Home Assistant values, graphs, weather, dates, calendars and analog clocks.
- A visual designer with a live preview, entity picker, color controls and reusable scene templates. Drag-and-drop scene and playlist editing is available in beta.3, and the Devices tab (from beta.2) provides independent scene and rotation control.
- Multilingual Designer and companion configuration: English, Deutsch, Français, Español, Italiano, Nederlands and Polski (beta.14).
- Saved scenes and repeating playlists, with temporary notifications from automations. Individual steps can have a Home Assistant entity condition from beta.4.
- Reusable public web API data sources that appear as Home Assistant sensors.
- Portable single-scene files; complete saved-configuration backup and merge are available from v1.0.0-beta.1.
- Adjustable brightness, automatic night mode and configurable physical buttons.

### Language

OrbDeck Designer follows your Home Assistant profile language. Change the language in your HA user profile and reopen the Designer if needed. Unsupported languages fall back to English. Saved scene names, entity IDs, API settings and custom text are not translated or modified. Native companion names follow HA translation and entity registry behavior; Date widgets with automatic language follow the HA system language, using display-safe abbreviations. Fixed firmware labels and technical diagnostics may remain in English. See the [language guide](docs/home-assistant.md#language).

### Complete configuration backup (development preview)

In v1.0.0 beta versions, open **OrbDeck Designer → Backup → Download configuration** to save all scenes, named rotations, API source definitions and device rotation assignments in one JSON file. To restore, choose the file, review the entity and device mappings, and confirm **Import configuration**. Existing conflicting items are kept as copies; protected API sources require their HTTP headers to be entered again if not already present on the destination.

This is not a full Home Assistant or ESPHome backup. It does not contain HTTP headers, Wi-Fi/API/OTA credentials, active rotation settings, current device presentation or live values. Keep a separate HA backup, and review private entity IDs, condition values, API URLs and scene text before sharing. Unconditional backups (v1), original simple conditions (v2), and extended range/attribute conditions (v3, beta.5) can be imported, as can countdown bundles (v4), formatted-text bundles (v5), and MDI bundles (v6). See the [configuration backup guide](docs/home-assistant.md#back-up-and-import-the-complete-configuration-development-preview). This feature is not in published v0.6.1.

## What you need

- A compatible Info Orbs build: original wiring, a classic ESP32 with 4 MB flash and five GC9A01 round 240 × 240 displays. See [hardware and wiring](hardware/README.md) and the [original project](https://github.com/brettdottech/info-orbs) for assembly information.
- Home Assistant 2026.11.0 or later, with ESPHome Device Builder 2026.11.0 or later available.
- Wi-Fi and a USB data cable for the first firmware installation.

No local programming tools or separate build computer are required. Installation, USB conversion/recovery, OTA updates and independent operation have been exercised on two existing compatible devices. The first-installation Designer onboarding has host test coverage, not a separate fresh HA installation; physical legacy multi-device migration and extended endurance remain separate acceptance checks.

## Quick start

### 1. Install the firmware with ESPHome

The firmware is the software that runs directly on the ESP32 inside your OrbDeck.

1. Open **ESPHome Device Builder** in Home Assistant (install it first if necessary).
2. Create a new ESP32 device. Use the classic ESP32 / ESP-IDF configuration and a unique device name. Save the initial configuration without installing generic starter firmware.
3. Open the device's YAML editor. Keep the existing Wi-Fi, API encryption and OTA settings. Add the following block at the top level, not inside another section. If a section already exists, merge its entries rather than creating duplicate sections.

```yaml
substitutions:
  clock_timezone: Europe/Berlin

packages:
  orbdeck:
    url: https://github.com/LeDomme/OrbDeck
    ref: stable
    files:
      - firmware/orbdeck-core.yaml
    refresh: 1d
```

Set your own time zone if needed. The stable channel selects released firmware; you do not need to edit its reference for every stable update.

4. Save and validate the configuration. Connect the ESP32 using a USB data cable and choose **Install** in Device Builder. For the first installation, use USB, not wireless installation. Back up any existing firmware you wish to preserve before overwriting it.
5. Wait for compilation and installation to complete. When the device connects to Wi-Fi and synchronizes its time, the clock should appear.

For the complete walkthrough, an example configuration, existing device migration and USB troubleshooting, see the [firmware installation guide](docs/device-builder.md).

### 2. Connect OrbDeck to Home Assistant

1. Open **Settings → Devices & services**.
2. Add the discovered ESPHome device, or choose **Add integration → ESPHome** and enter its hostname or IP address.
3. Enter the API encryption key from the ESPHome device configuration if asked.
4. Open the ESPHome device. You should see controls such as **Clock Face** and **Clock Brightness**.

The clock can run without the OrbDeck integration. For custom layouts and Home Assistant data, continue to the next step.

### 3. Install the OrbDeck integration

1. Open the Marketplace button at the top of this page, or open **Settings → Marketplace → Add from link** and enter `https://github.com/LeDomme/OrbDeck`.
2. Connect GitHub if prompted, choose Integration if asked, then install the matching published release of OrbDeck.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration → OrbDeck**.
5. Select your connected ESPHome device's action prefix (normally its device name with underscores).
6. Open **OrbDeck Designer** in the sidebar with an administrator account.

You should now have two device entries: the ESPHome device for clock and hardware controls, and the OrbDeck companion device for your scenes and rotations. They use the same local ESPHome connection.

## Create your first scene

A scene is a saved layout for all five displays.

1. Open **OrbDeck Designer → Scenes**. On a fresh installation, the empty Default scene opens automatically. Otherwise, choose a saved scene or **New scene**.
2. Give the scene a name, such as Office.
3. Click the first round preview. Choose **Sensor**, select a temperature sensor from Home Assistant and pick a color.
4. Repeat for the other displays, or set unused displays to **Disabled**.
5. Click **Save scene**.
6. From beta.2, open **OrbDeck Designer → Devices**, select Office on the appropriate device and press **Activate scene**. The existing controls in **Settings → Devices & services → OrbDeck companion** also work.

The Designer remembers your selected scene and orb while switching tabs in the same session. Leaving an unsaved draft asks you to discard the changes. Selecting or clearing a scene in the Designer never changes which scene is active on a device.

The preview does not change the physical displays until you activate a saved layout. Use **Return to clock** to go back to the clock and stop any rotation.

### Start from a scene template

1. Open **Scenes → Scene templates** and choose Room climate, Weather, Energy or 3D printing.
2. Select your own Home Assistant entities. A source used in multiple orbs, such as temperature and its history, only needs to be selected once. For 3D printing, choose the actual unit of the remaining-time sensor.
3. If you do not have a source, leave it empty. Select **Disable orbs without selected sources** to leave those displays black, or configure them after creating the draft.
4. Click **Create draft**. Adjust the suggested name, colors, widgets and sources in the normal editor.
5. Click **Save scene** once all enabled orbs have valid sources. Then activate the saved scene on a device whenever you want.

Templates never overwrite or automatically activate existing scenes. They produce ordinary layouts that can be exported, backed up and used in rotations. No particular sensor integration or vendor is required. See the [template guide](docs/home-assistant.md#start-from-a-scene-template).

### Rearrange your orbs (from v1.0.0-beta.3)

In the live preview, drag a grip below an orb onto another orb to swap their complete widget settings. The selected widget follows its new position. Alternatively, select an orb and use the left/right arrows. Multi-Orb layouts cannot be rearranged. Save the scene to apply edits; dropping outside the preview or cancelling a drag leaves the draft unchanged.

### Widgets at a glance

| Widget | Example |
| --- | --- |
| Sensor / Large value | Room temperature, power consumption |
| Status | Online/offline, door open/closed |
| Text | A short message or text entity |
| Gauge / Progress | CO₂ level, battery charge, print completion |
| Graph | Temperature or energy history |
| Date / Calendar | Today's date, monthly overview, next appointment, countdown, agenda or event count |
| Weather | Current conditions or daily forecasts |
| Analog Clock | Local time or time in another city |
| Countdown | HA timer, fixed date/time (native date and time pickers), timestamp entity or remaining-duration sensor |
| Multi-Orb Text / Value / Progress / Graph | A single layout stretching across all five displays |
| Disabled | Black screen or a short placeholder |

Widget types are listed alphabetically within their categories. Colors, labels, units and numeric precision can be customized. The HEX color picker accepts six digits with or without a leading # (for example `67E878` or `#67E878`). Use color thresholds for numeric warnings, and status mappings for states such as on/off. A unit override changes the displayed text, not the underlying measurement. For examples and all available settings, see the [widget and designer guide](docs/home-assistant.md#create-widget-scenes).

For a **Sensor** widget, choose **Symbol → Material Design Icon (MDI)** to select an icon using Home Assistant's icon picker (or enter its `mdi:...` name). Beta.13 includes 7,447 named icons from MDI 7.4.47, rasterized locally in the companion; only the selected 24×24 mask is sent to the device. Existing 12 symbols are unchanged. See [sensor symbols](docs/home-assistant.md#sensor-symbols-and-mdi) for examples, limitations and licensing.

From beta.11, **Text** has alignment, font size and a line limit. From beta.12, Medium and Small limit glyph height to about 42 and 28 pixels for visibly different sizes even with common short labels; Auto retains the largest fit. **Multi-Orb Text** has alignment for short static messages, scroll mode and speed. See [text formatting](docs/home-assistant.md#text-formatting-from-beta11) for display behavior, firmware requirements and downgrade notes.

## Clock and physical buttons

On the **ESPHome device** page, select your clock face, 12/24-hour format, colon behavior and brightness. Digital and Digital Glow can also use custom colors.

The three buttons change brightness (left/right) and clock face (middle) by default. Short and long presses can be configured independently. Enable Night Mode and set its start time, end time and brightness to automatically dim the display at night.

See [clock controls](docs/home-assistant.md#clock-and-physical-buttons) for the full settings and display diagnostics.

## Manage devices (from v1.0.0-beta.2)

Open **OrbDeck Designer → Devices** for an overview of your configured OrbDecks. Each card shows connection status, the native effective presentation when reported, the selected widget scene and rotation status. The cards refresh while this tab is open.

Select a scene and click **Activate scene**, or choose a saved playlist and click **Assign rotation** and **Start rotation**. **Return to clock** stops the normal rotation; **Stop rotation** also cancels a pending restart. Offline devices retain their assignments but cannot activate a display until connected.

Use **ESPHome controls / diagnostics** for native hardware settings such as brightness and clock face, and **Companion settings** for integration controls. See the [device management guide](docs/home-assistant.md#manage-devices-from-v100-beta2). This feature is not in published stable v0.6.1 or beta.1.

## Scene rotation

A rotation is a playlist of saved scenes and clock views.

1. Open **OrbDeck Designer → Rotation**. Choose a saved playlist from the initially empty selector, or create one. The selection is retained when switching Designer tabs during the session.
2. Create a rotation and add at least two steps, for example Clock for 120 seconds and Office for 30 seconds.
3. Drag a step's grip to move it to another position (from beta.3), or use the up/down arrows. Save the rotation.
4. Open **OrbDeck Designer → Devices** (from beta.2), choose the playlist on the desired device, press **Assign rotation**, then **Start rotation**. Alternatively use the existing Rotation and Scene rotation controls on its companion device page.

The playlist repeats automatically. Turn the switch off to return to the clock. Saving or assigning changed steps restarts previously enabled affected rotations from the beginning, or waits until an offline device is available. Disabled rotations stay off, and fewer than two steps disable rotation. Interrupted saves cannot reactivate stale enable intent. Temporary notifications do not stop the rotation.

### Conditional rotation steps (from v1.0.0-beta.4)

Select **Add condition** beside a rotation step, choose **State** or **Numeric state**, and select a Home Assistant entity. Optionally select a scalar attribute. State conditions compare exact text (for example, a printer's binary sensor **Is** `on`). Numeric conditions let you set a lower limit (**Above**), upper limit (**Below**), or both, using fixed numbers or other entities' numeric states. Enable **Include equality** when equality should match. Click **Done** to collapse the condition, then save the playlist.

Conditions are checked before entering a step; a displayed step finishes its configured duration. Missing, unknown and unavailable entities or attributes do not match, including **Is not**. Numeric values use their actual units without conversion. If all steps are skipped, the base clock is shown and the playlist retries every five seconds; the Devices tab shows **Waiting for conditions**. Existing simple comparisons and unconditional steps remain supported. See [the condition guide](docs/home-assistant.md#conditional-rotation-steps-from-beta4).

## Home Assistant automations

You can set up automations using Home Assistant's visual editor. For example, show a message when your 3D printer finishes:

1. Create an automation in **Settings → Automations & scenes** and select the printer's completion trigger.
2. Add the action **OrbDeck: Show notification**.
3. Choose your OrbDeck companion device, enter a notification ID such as `printer_finished`, choose Text message, enter your message and set the duration to 60 seconds.
4. Save and test the automation.

You can also show a saved scene, set notification priorities, dismiss messages or control scene rotation. See [automation examples](docs/home-assistant.md#home-assistant-automations). No notification setup is needed in the OrbDeck Designer itself.

## Optional: web API data sources

If the data you want is not already available in Home Assistant, open **OrbDeck Designer → Data Sources**. Choose a saved source from the initially empty selector or click **New source**. The selected saved source is remembered when switching Designer tabs during the session. Enter a public web API URL, select the returned value and test it before saving. The new sensor can then be selected like any other Home Assistant sensor.

See [data sources](docs/home-assistant.md#reusable-api-data-sources) for a worked example and credential precautions. Only public HTTP(S) endpoints are supported. Never use a secret-bearing URL or select sensitive response fields as sensors; filtered responses are not a guarantee of secret detection. Prefer existing HA integrations for devices and services you already use.

## Updates and troubleshooting

### Update the companion

Install the matching newer published release through Marketplace and restart Home Assistant. Companion-only fixes do not necessarily require a firmware update. Before downgrading, stop affected rotations and restore a backup from the target version or remove incompatible countdown widgets, conditions, custom text formatting and MDI selections. Downgrading to an earlier firmware alone falls back to plain sensor values for MDI selections. Beta.4 supports only simple state and numeric comparisons, not range/attribute conditions added in beta.5; older companions do not enforce rotation conditions.

### Update the firmware

In Device Builder, keep `ref: stable` for normal stable updates. When a new release is announced, validate, compile and install the firmware. No automatic flashing occurs. Keep the device name, API encryption key and OTA password unchanged. Beta users should wait for a matching or newer stable release before switching channels.

See [updates and rollback](docs/device-builder.md#future-updates) for fixed versions and backup guidance.

### Common problems

| Problem | First thing to check |
| --- | --- |
| Clock displays dashes | Wi-Fi, time synchronization and time zone |
| OrbDeck cannot find the device | Native ESPHome connection and matching firmware |
| Designer is missing | HA restart, administrator account, refresh browser |
| Saved scene is not displayed | Select Widget scene or press Activate scene |
| NO DATA or STALE | HA connection and source entity availability |
| Rotation does not start | Assign a rotation with at least two steps |
| Rotation is waiting for conditions | Check the selected entities, raw states and numeric thresholds |
| Firmware installation fails | USB data cable, Wi-Fi, credentials and Device Builder logs |

See the [installation troubleshooting guide](docs/device-builder.md#troubleshooting) or [usage troubleshooting guide](docs/home-assistant.md#troubleshooting) for more help.

## Documentation

| Guide | Purpose |
| --- | --- |
| [Hardware](hardware/README.md) | Compatible hardware and wiring |
| [Firmware installation](docs/device-builder.md) | First installation, updates and recovery |
| [Home Assistant user guide](docs/home-assistant.md) | Designer, widgets, clock, rotations and automations |
| [Releases](https://github.com/LeDomme/OrbDeck/releases) | Published versions and release notes |

## Development and license

OrbDeck is open source. See [LICENSE](LICENSE), [artwork credits](assets/README.md) and the original [Info Orbs project](https://github.com/brettdottech/info-orbs).

For contributors only: [development guide](docs/development.md), [architecture](docs/architecture.md), [roadmap](docs/roadmap.md), [changelog](CHANGELOG.md) and [contributing](CONTRIBUTING.md). Please [report security issues privately](SECURITY.md).
