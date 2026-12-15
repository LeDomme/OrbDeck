# ESPHome Device Builder (experimental)

The primary installation target is a **blank, compatible classic ESP32 with 4 MB flash**, connected to the original five-display Info Orbs hardware. No original firmware or previous OrbDeck installation is required. Device Builder downloads the firmware package, compiles the complete image and installs it over USB. Later updates use OTA. No local Linux, WSL or Python setup is necessary. A complete automatic-artwork package builds both Nixie artwork faces, VFD and Retro LED using ESPHome's own Python environment.

ESPHome 2026.11.0 or later is required. The package uses the original wiring and native ESP-IDF. The core-package build and flash were confirmed on one existing ESP32 using new local credentials. Artwork-enabled firmware was subsequently built and displayed successfully on the same device. OTA transport was confirmed; a truly blank device and exact partition usage remain outstanding.

## Fresh installation

1. Open Device Builder and create a new ESP32 device configuration. Save it without installing the generic starter firmware. The board does not have to be online yet.
2. Keep the Device Builder wizard's local `esphome`, `esp32`, `logger`, `api`, `ota` and `wifi` blocks. See [device-builder.example.yaml](../firmware/device-builder.example.yaml). Add the top-level `substitutions` and `packages` blocks. Use a unique name for each unit. Keep an existing optional fallback AP and captive portal if desired. The examples use the stable channel, currently pointing at the published v0.5.0 release. Use an exact release reference if required.
3. Keep the wizard's generated API encryption key (generate a new one if it was exposed) and configure a strong unique OTA password in the local `ota` block. The ordinary `wifi_ssid` and `wifi_password` secrets already referenced by the wizard are sufficient. No additional global API or OTA secrets are required. The remote `orbdeck-core.yaml` has no secret references; it only adds the shared hardware and application configuration. Local YAML remains responsible for all device-specific credentials. Never commit credentials.
4. Save, validate and compile. The first compilation creates a full factory image, not just an OTA update. Check that the application fits its partition.
5. Connect the ESP32 via a USB data cable. Choose Install and a suitable USB installation target (the computer running the browser or the Device Builder/HA host). Alternatively select Manual download, choose the factory image and install it through [ESPHome Web](https://web.esphome.io/). A genuinely blank ESP32 does not need a backup of an existing firmware. If the board contains the original Info Orbs firmware or other valuable data, make a complete private backup first as described in [backup instructions](development.md#backup-before-any-upload).
6. After boot, the device connects to Wi-Fi using DHCP. It does not need a preconfigured IP address. Connect the discovered ESPHome device to HA and install the OrbDeck companion through Marketplace.

The common package provides the displays, GPIO configuration, buttons, clock and widget actions. The local device configuration supplies network credentials, API encryption and OTA authentication. No preliminary ESPHome flash or old installation is required. A board without the five connected displays can be used to test compilation, flashing and Wi-Fi, but it does not verify physical display rendering.

The development package defaults to automatic artwork. During code generation it reads all four project PNG sets from the package checkout and converts all 48 glyphs to 160 × 160 indexed, tiled artwork. The original Info Orbs JPEGs are no longer fetched or embedded since beta 13; beta 15 removes the legacy face option. No local header or manual dependency installation is required. The beta 16 package must contain all four generated PNG sets; incomplete revisions fail with an explicit error. No upstream artwork download is necessary. Confirm partition fit before OTA. For a deliberate procedural-only build set `nixie_assets_header: clock_assets_stub.h` under substitutions.

## Existing OrbDeck migration (optional)

Use [device-builder.migration.example.yaml](../firmware/device-builder.migration.example.yaml) for a unit already running OrbDeck. Retain the existing name, API encryption key and OTA password. An optional `wifi.use_address` may point to the existing unit if mDNS fails. It is not required for fresh installations.

Only if you want to preserve a custom, previously generated header rather than use the automatic default:

1. Back up the existing device configuration. Copy `firmware/clock_assets_generated.h` from the existing local project using a file manager. Do not copy secrets or flash dumps.
2. In the actual Device Builder configuration directory, place it at `orbdeck-assets/clock_assets_generated.h` beside the device YAML.
3. Uncomment the `nixie_assets_header` substitution in the migration example. ESPHome 2026.11 searches the main configuration directory before the remote package's declaring directory.
4. Validate and compile without installing. Do not overwrite a working photographic build with the procedural example unintentionally.
5. After successful compilation and size checks, use OTA to the existing OrbDeck. Keep the same device name and credentials.

For a board containing original Info Orbs firmware, use a verified full backup and first install the new factory image over USB. The original OTA layout differs.

## Future updates

### Choose an update channel

For everyday use, keep the same reference in your device configuration:

```yaml
packages:
  orbdeck:
    url: https://github.com/LeDomme/OrbDeck
    ref: stable
    files:
      - firmware/orbdeck-core.yaml
    refresh: 1d
```

The stable branch initially points to the published v0.5.0 tag. It is not the development branch and will only advance to an owner-approved published stable release. Do not omit the reference: that may select the repository's development branch. Beta testers should continue to use an explicit beta tag or tested commit until a matching or newer stable release is published.

When an update is announced:

1. Back up Home Assistant and the local device configuration. Leave device names, network settings, encryption keys and OTA credentials unchanged.
2. Check the release notes for the firmware and companion versions. Use the same published stable release for both for the supported baseline.
3. Validate and compile in Device Builder. Verify the size fits the application partition. Install over OTA on an existing compatible device only after compilation succeeds.
4. Update the companion in HA as needed and restart HA. Check the clock, widgets and existing scenes.

The package refresh interval controls when cached Git sources may be refreshed during ESPHome configuration processing or builds. It is not an automatic installation schedule and does not guarantee that Device Builder displays a new update badge. Source refresh and installation through the new branch name still require a real Device Builder smoke test.

### Fixed versions and rollback

Use `ref: v0.5.0` to select the currently published stable release instead of following the channel. To pin an immutable revision, use the commit SHA shown on the release page. For older firmware, select a release that contains `firmware/orbdeck-core.yaml`; v0.3.0 does not contain this package.

Do not switch a device already on v0.6.0 beta to the current stable channel just to test it: that would request older firmware. New widgets and notification features may require matching firmware; do not assume all features work with a mixed-version installation. A companion downgrade is not a storage migration strategy: restore a compatible HA backup if an older companion cannot understand newer data. Keep existing preferences and credentials, check release compatibility and use the documented USB recovery procedure if OTA is not suitable. Companion-only updates do not require flashing firmware. A custom local artwork override is optional; the normal package includes the artwork.

## Validation status

Remote package include resolution was checked against ESPHome 2026.11 source. The original secret-dependent remote example failed validation in the tester's setup; the exact validation error was not supplied. The package now separates credentials from shared configuration. The tester successfully built and reflashed an existing ESP32 using Device Builder with the new core package, changed device name, and local secret references. The procedural clock build does not contain the photographic assets. A genuinely blank-device install and migration with a custom local artwork header remain to be verified. The local build remains the fallback.

The 24 generated PNGs were committed in `ad4232e575d4743dcd377b6bdc4ad74d35c8c747`. The tester confirmed successful Device Builder artwork-enabled installation and that the graphics are displayed. No manual local header was required. OTA through Device Builder was confirmed; exact compilation statistics were not reported. This was the earlier artwork bring-up revision. The examples previously pinned the validated v0.5.0 firmware revision `9b141eb3363653fee96239ca1a39053c0b2f83da`. The published release points to the same runtime code and is now the initial stable branch target. The release commit changes documentation and example references only. Owner-reported final validation on 2026-12-11 at `9b141eb3363653fee96239ca1a39053c0b2f83da`: 78 Python tests, JavaScript syntax check, both JavaScript test programs and all nine C++ host test programs passed. Firmware compiled and was flashed successfully. Flash 1709251/1835008 B (93.1%, 125757 B reported margin before padding); static DRAM 62164/180736 B (34.4%). Runtime heap and extended validation were not measured.
