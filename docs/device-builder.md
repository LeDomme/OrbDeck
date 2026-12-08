# ESPHome Device Builder (experimental)

The Device Builder can fetch OrbDeck's existing firmware YAML and C++ headers as a remote package, then compile and upload from the browser. No local Linux, WSL, Python environment or Git checkout is necessary. ESPHome 2026.11.0 or later is required; that version's file validation resolves includes beside a remote package's declaring YAML and secret loading falls back to the main configuration directory.

## Set up the device

1. Open ESPHome Device Builder and create a device configuration or edit a dedicated test configuration. Replace its YAML with the contents of [the package example](../firmware/device-builder.example.yaml). Keep any existing working device configuration backed up.
2. In Device Builder's secrets editor, set the four required keys: `wifi_ssid`, `wifi_password`, `api_encryption_key`, `ota_password`. For an existing OrbDeck use its **existing** encryption key, OTA password and device name. If the names of the secrets differ, adapt the configuration or add aliases in the secrets editor. Never publish real values.
3. Set a unique device name for additional units and your timezone. Validate the configuration, then compile/download a binary before installing.
4. For a first installation, make a complete private backup of the original Info Orbs flash, as described in [backup instructions](development.md#backup-before-any-upload). The browser can install the compiled factory image over USB using ESPHome Web on a supported browser. Do not use the original firmware OTA mechanism; the partition layouts differ.
5. For a device already running OrbDeck with a working OTA layout, use wireless installation in Device Builder only after confirming the configuration and image are correct.

The example pins the remote package to v0.2.0; choose a different tested firmware ref only deliberately. The companion version and firmware version do not have to change together. Keep the existing device name to preserve action names and HA configuration.

## Clock artwork

The example uses the procedural clock (the stub header). It does not include the locally prepared original photographs, soft-glow or HD sets. **Do not overwrite a working photographic build with this example if you want to retain the appearance.** Supporting an easy artwork-enabled builder installation is a separate step. No original or unverified third-party artwork is redistributed here.

## Validation status

Remote package path handling was checked against the pinned ESPHome source, but this exact configuration has not yet been validated or compiled in a Device Builder instance. Test validation and compilation before uploading. The existing local firmware build route remains supported.
