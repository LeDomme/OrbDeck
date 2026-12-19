# Install and update OrbDeck firmware

This guide uses **ESPHome Device Builder in Home Assistant**. You do not need to install development software on your computer. The firmware runs on the ESP32; the separate OrbDeck integration provides the designer and live Home Assistant layouts.

For normal use, install compatible published stable firmware and companion versions. The stable v0.6.1 companion works with v0.6.0 firmware. For v1.0.0-rc.1 testing, use the matching companion with the already installed v1.0.0-beta.13 firmware, or use the RC tag once published. They have identical firmware source and artwork. The stable channel follows approved published releases; do not downgrade a newer installation simply to follow these instructions.

## Fresh installation

### Before you start

- Assemble a compatible OrbDeck using the [hardware profile](../hardware/README.md) and original Info Orbs wiring. Use a classic ESP32 with 4 MB flash.
- Have Home Assistant and ESPHome Device Builder 2026.11.0 or later available.
- Have a USB data cable and Wi-Fi network ready.
- If the ESP32 already contains firmware you want to keep, make a private backup before flashing. See [advanced backup and recovery](development.md#backup-before-any-upload). A truly blank board needs no old firmware.

### 1. Create an ESPHome device

Open ESPHome Device Builder from Home Assistant. If it is not installed yet, install ESPHome Device Builder using the HA app store. Create a new ESP32 device with a unique name, such as orbdeck-office. Use a classic ESP32 with the ESP-IDF framework. Save the initial device configuration; do not install generic starter firmware.

### 2. Add the OrbDeck package

Open **Edit** on the new device. Device Builder creates the local settings for the board, Wi-Fi, API encryption and OTA updates. Keep them. If necessary, choose the original compatible board configuration from [the complete example](../firmware/device-builder.example.yaml).

Add these two top-level sections at the end of the configuration. YAML indentation matters: align the section names with the existing `esphome:` and `wifi:` lines. If substitutions or packages already exists, add the entries to that section instead of adding it twice.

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

Choose your actual IANA time zone (for example Europe/Berlin or America/New_York). Keep the generated API encryption key and a strong unique OTA password. Do not copy example credentials into a real device or share your device YAML containing credentials. The shared package supplies all five display configurations, GPIO settings, clock artwork and widget actions. No extra artwork download or manual header generation is necessary.

### 3. Validate, compile and install

1. Save the device configuration and use Device Builder's **Validate** option. Correct any configuration errors before installing.
2. Connect your ESP32 using a USB data cable.
3. Choose **Install**, then an appropriate USB installation method for the computer or HA host to which the ESP32 is connected. Device Builder compiles the firmware for you. Check that the application fits the available flash partition.
4. If direct browser installation is unavailable, choose **Manual download**, select the complete factory image and use [ESPHome Web](https://web.esphome.io/) to install it over USB in a supported browser. Do not use an OTA-only image for first installation.
5. After installation, the ESP32 reboots, connects to Wi-Fi and synchronizes time. A clock should appear on the displays.

The first compilation may take longer than subsequent builds. Do not unplug the ESP32 while it is being flashed. If it is already running compatible OrbDeck firmware, wireless updates may be possible instead.

### 4. Connect to Home Assistant

Open **Settings → Devices & services**, add the discovered ESPHome device (or add ESPHome manually using its hostname or IP address), and enter the API encryption key if prompted. The native device page should show Clock Face, Clock Brightness and other controls.

Then follow [Install the OrbDeck integration](home-assistant.md#install-the-orbdeck-integration). You do not need to create a second ESPHome connection.

## Existing OrbDeck migration (optional)

If you already use OrbDeck, back up your HA configuration and device YAML. Retain the **existing device name, API encryption key, OTA password and Wi-Fi settings**. Add the package block above to your local Device Builder configuration only when its release is compatible with your installed version. See [migration example](../firmware/device-builder.migration.example.yaml). A fixed IP is not normally needed; if discovery fails, the optional Wi-Fi use_address can specify the existing device's address.

Validate and compile first. Use OTA only with compatible existing firmware and partition layout. An original Info Orbs firmware uses a different OTA layout: back it up and install the complete factory image over USB. Custom artwork owners may use the optional local header substitution described in the migration example; everyone else should keep the automatic artwork default.

## Future updates

### Choose an update channel

For stable use, leave `ref: stable` in your device configuration. This branch advances only to approved, published stable releases. Do not omit the reference; that may select development code.

1. Back up Home Assistant and your device configuration.
2. Check the [release notes](https://github.com/LeDomme/OrbDeck/releases) and confirm that the firmware and companion versions are compatible. Skip reflashing for companion-only updates when the release notes explicitly permit it.
3. Open Device Builder, validate and compile the device. Confirm that the firmware fits its application partition, then install over Wi-Fi if the device is online and OTA-compatible.
4. Install the matching companion update through Marketplace if needed and restart Home Assistant. Check the clock, scenes and rotation.

The refresh setting controls when cached package files may be refreshed during configuration processing/builds. It does not automatically flash a device or guarantee an update badge. An integration-only update may not need a firmware flash.

### Fixed versions and rollback

If you want to remain on an exact published version, replace `ref: stable` with its tag, for example `ref: v0.5.0`, or the exact commit from the release. A newer beta installation should retain its existing reference until a suitable stable release is available.

Do not downgrade the companion expecting newer stored layouts to work unchanged. Restore a compatible Home Assistant backup if necessary. Only use versions containing the shared firmware package (v0.3.0 does not). For an incompatible partition layout or failed OTA, use USB recovery with the appropriate complete factory image. Keep the device credentials private.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| Configuration will not validate | Check indentation, duplicate YAML sections, compatible ESP32 board and Device Builder version. |
| No USB device | Try a USB data cable and a supported browser or connect to the HA host. |
| Device cannot connect to Wi-Fi | Check the Wi-Fi network and credentials in the local YAML. |
| ESPHome cannot discover the device | Use its hostname/IP address manually; check connectivity and the API encryption key. |
| Clock shows dashes | Wait for time synchronization; verify network connectivity and the chosen time zone. |
| Displays are blank or incorrect | Check the original wiring, power and display orientation; run Display Test from the native ESPHome device. |
| OTA fails | Check Wi-Fi, OTA credentials and logs; do not repeatedly flash an image that does not fit. Use USB recovery if needed. |

For a problem with the physical build, see [hardware details](../hardware/README.md). For advanced backup, custom artwork, serial diagnostics and alternative build methods, see the [developer guide](development.md).

## Validation status

The package-based Device Builder build, artwork display, USB conversion/recovery and OTA installation have been exercised on existing compatible units; independent operation on two devices has been accepted. A genuinely blank-device installation and physical legacy multi-device migration were not separately verified. The stable branch currently matches the published v0.6.0 firmware tag. The v1.0.0 release candidate requires final full compilation, partition fit and endurance acceptance before advancing stable. Detailed test evidence belongs in the [roadmap](roadmap.md), not in the installation steps.
