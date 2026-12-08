# ESPHome Device Builder (experimental)

The primary installation target is a **blank, compatible classic ESP32 with 4 MB flash**, connected to the original five-display Info Orbs hardware. No original firmware or previous OrbDeck installation is required. Device Builder downloads the firmware package, compiles the complete image and installs it over USB. Later updates use OTA. No local Linux, WSL or Python setup is necessary for the procedural build.

ESPHome 2026.11.0 or later is required. The package uses the original wiring and native ESP-IDF. The Device Builder path has not yet been validated on hardware; compile successfully before uploading.

## Fresh installation

1. Open Device Builder and create a new ESP32 device configuration. Save it without installing the generic starter firmware. The board does not have to be online yet.
2. Replace the generated YAML with [device-builder.example.yaml](../firmware/device-builder.example.yaml). It pins the published v0.3.0 release. Use a unique name for every OrbDeck and adjust the timezone.
3. In the Device Builder secrets editor, provide `wifi_ssid`, `wifi_password`, `api_encryption_key` and `ota_password`. Use the intended Wi-Fi credentials and unique generated API/OTA credentials for a new unit. The Device Builder's starter configuration can supply generated values. Keep them private. The current package uses these four secret names; do not overwrite existing shared secrets needed by other devices. Per-device secret customization is a follow-up improvement.
4. Save, validate and compile. The first compilation creates a full factory image, not just an OTA update. Check that the application fits its partition.
5. Connect the ESP32 via a USB data cable. Choose Install and a suitable USB installation target (the computer running the browser or the Device Builder/HA host). Alternatively select Manual download, choose the factory image and install it through [ESPHome Web](https://web.esphome.io/). A genuinely blank ESP32 does not need a backup of an existing firmware. If the board contains the original Info Orbs firmware or other valuable data, make a complete private backup first as described in [backup instructions](development.md#backup-before-any-upload).
6. After boot, the device connects to Wi-Fi using DHCP. It does not need a preconfigured IP address. Connect the discovered ESPHome device to HA and install the OrbDeck companion through Marketplace.

The full firmware package provides the displays, GPIO configuration, buttons, clock, widget actions, encrypted native API and OTA configuration. No preliminary ESPHome flash or old installation is required. A board without the five connected displays can be used to test compilation, flashing and Wi-Fi, but it does not verify physical display rendering.

The fresh package uses the built-in procedural clock artwork. The fully automatic installation of the three photographic Nixie styles on a new unit is not implemented yet; no previous generated header is required for the basic firmware. This remains a 0.4.0 acceptance goal.

## Existing OrbDeck migration (optional)

Use [device-builder.migration.example.yaml](../firmware/device-builder.migration.example.yaml) for a unit already running OrbDeck. Retain the existing name, API encryption key and OTA password. An optional `wifi.use_address` may point to the existing unit if mDNS fails. It is not required for fresh installations.

To retain prepared photographic designs:

1. Back up the existing device configuration. Copy `firmware/clock_assets_generated.h` from the existing local project using a file manager. Do not copy secrets or flash dumps.
2. In the actual Device Builder configuration directory, place it at `orbdeck-assets/clock_assets_generated.h` beside the device YAML.
3. Uncomment the `nixie_assets_header` substitution in the migration example. ESPHome 2026.11 searches the main configuration directory before the remote package's declaring directory.
4. Validate and compile without installing. Do not overwrite a working photographic build with the procedural example unintentionally.
5. After successful compilation and size checks, use OTA to the existing OrbDeck. Keep the same device name and credentials.

For a board containing original Info Orbs firmware, use a verified full backup and first install the new factory image over USB. The original OTA layout differs.

## Future updates

Change the package `ref` to an explicitly tested release and install from Device Builder. Retain the local artwork header when used. Companion-only Marketplace updates do not need a firmware flash.

## Validation status

Remote package include resolution was checked against ESPHome 2026.11 source. Fresh Device Builder validation, factory compilation, USB installation, OTA and migration with local artwork still require practical testing. The local build remains the fallback.
