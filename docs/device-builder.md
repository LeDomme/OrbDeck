# ESPHome Device Builder (experimental)

Build OrbDeck through Home Assistant's ESPHome Device Builder using the same firmware package as the local build. The configuration, compilation and subsequent OTA updates can be managed through the browser. The package uses the original wiring, native ESP-IDF and ESPHome 2026.11.0 or later.

This migration path is ready for validation, not yet a tested installation. Do not upload until the configuration validates, compilation succeeds and the flash image fits. The first USB installation still requires an appropriate full-flash backup.

## 1. Prepare the device configuration

Open Device Builder. Create a configuration for a new unit, or create a YAML configuration for an existing unit that is not already managed by Device Builder. If a configuration exists, back it up and edit it instead of creating a duplicate.

Replace the generated YAML with [device-builder.example.yaml](../firmware/device-builder.example.yaml). It pins `ref: v0.3.0`; publish that release before using this example. Set your existing device name and timezone. For a new device use a unique name. Retain the existing device name, API key and OTA password for a migration; changing them can break the native connection or action names.

In the Device Builder secrets editor, provide these keys (do not overwrite shared secrets used by other devices without checking):

- `wifi_ssid`
- `wifi_password`
- `api_encryption_key`
- `ota_password`

Use the values already configured in the existing firmware, or generate unique credentials for a new device. The example uses these exact secret names. If another device uses the same keys with different credentials, use a separate config-specific override with different secret names rather than replacing the shared secrets. Never commit credentials.

If mDNS is unreliable, uncomment `wifi.use_address` in the YAML and replace the example address with the actual OrbDeck IP.

## 2. Preserve your existing Nixie designs

A local generated C++ header already contains all the prepared artwork and tile decoder. It can be reused directly; there is no need to run Python, Pillow or LZ4 during each future update.

For an existing local build that already uses `firmware/clock_assets_generated.h`:

1. Copy that generated file from the existing project using your file manager. On Windows, WSL files are available via `\\wsl.localhost\<distribution>\home\<user>\src\OrbDeck\firmware`. The WSL distribution and username may differ. Do not copy `secrets.yaml` or flash dumps.
2. In the directory containing the Device Builder device YAML, create a folder named `orbdeck-assets` and place the file there as `clock_assets_generated.h`. Use a file-management add-on or a network share with access to the actual ESPHome configuration directory. The path is relative to the YAML, not to the Git checkout.
3. Uncomment the `nixie_assets_header: orbdeck-assets/clock_assets_generated.h` substitution in the example YAML.
4. Save the YAML and retain a backup of the header. Check that Device Builder validates the include successfully.

ESPHome 2026.11 resolves includes first relative to the main configuration directory and then beside the declaring package file. Therefore the device-specific header can remain outside the downloaded repository. Other firmware headers are supplied by the GitHub package.

Without the substitution, the default package uses the procedural fallback. Do **not** flash that configuration over a photographic build if you want to retain its appearance. The optional prepared header is a private build input; the original artwork is not redistributed by OrbDeck. A no-terminal artwork preparation path for fresh installations is a follow-up milestone.

## 3. Validate and compile without installing

Use the Device Builder menu **Validate**, then **Install → Manual download** (choose the appropriate firmware image when offered). Compilation must finish successfully; check app partition usage and the include list. Use the same board, flash size, display settings and existing artwork header as the previously working build. Do not flash merely because configuration validation passed.

If the remote package or includes fail to resolve, keep the working firmware unchanged and report the full validation output. The original local ESPHome build remains the fallback.

## 4. Install

- **Existing OrbDeck:** after successful validation and compilation, install wirelessly using the same device name, IP, API key and OTA password.
- **Original Info Orbs firmware:** first make a verified full backup. Use the compiled factory image over USB via a supported browser/ESPHome Web. Do not use the original firmware's OTA mechanism; the partition layout differs. See [backup and recovery instructions](development.md#backup-before-any-upload).

Once flashed, confirm the clock faces, native ESPHome connection, companion actions and existing scenes. For later firmware updates, change the package `ref` to an explicitly tested release and install from Device Builder. Retain the same local artwork header and credentials. Regenerate the header only if the artwork or its format changes. Companion-only updates in Marketplace do not require a firmware upload.

## Validation status

Remote package include resolution was checked against the pinned ESPHome source. Device Builder validation, compilation, OTA migration and artwork rendering have not yet been verified on this path. This guide deliberately separates validation from flashing. The existing firmware build path remains supported.
