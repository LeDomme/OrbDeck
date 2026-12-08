# Development and hardware bring-up

## Browser-based alternative

The experimental [ESPHome Device Builder guide](device-builder.md) describes a fresh-installation remote package for building and flashing a blank compatible ESP32 in the HA browser. No preliminary firmware or fixed IP is needed. The shared `firmware/orbdeck-core.yaml` contains no credential references; the Device Builder YAML retains its own network/API/OTA configuration. The CLI `firmware/orbdeck-test.yaml` wrapper includes the same core locally and preserves the existing secret names and command-line substitutions. An existing generated photographic header can be copied into the Device Builder configuration directory and reused through the nixie_assets_header substitution. Validate and compile before flashing; the browser-based path is not yet tested.

## Toolchain

ESPHome 2026.11.0, native ESP-IDF. Run from the repository root in Linux/WSL:
```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp firmware/secrets.example.yaml firmware/secrets.yaml
```
Replace ALL dummy secrets before flashing. Generate a unique API key (32 random bytes, base64) and a unique OTA password. Do not copy real credentials into CI or Git.

```sh
esphome config firmware/orbdeck-test.yaml
esphome compile firmware/orbdeck-test.yaml
```
Alternatively use the pinned image:
```sh
docker run --rm -v "$PWD:/config" ghcr.io/esphome/esphome:2026.11.0 config firmware/orbdeck-test.yaml
docker run --rm -v "$PWD:/config" ghcr.io/esphome/esphome:2026.11.0 compile firmware/orbdeck-test.yaml
```

## Verified CI baseline

[Build 47721578103](https://github.com/LeDomme/OrbDeck/actions/runs/47721578103) passed validation and compilation for commit 05f859e70d541e35400e6e6ffe4b1d7b0fd12238 with ESPHome 2026.11.0 and native ESP-IDF. Reported image size: 784315 bytes (42.7% of 1835008); static DRAM: 46164 bytes (25.5% of 180736); IRAM: 79355 bytes (60.54% of 131072). The initial on-device test confirmed 14,400 bytes per panel (72,000 bytes total) and 124,416 bytes of free internal heap after the first redraw, before Wi-Fi association.

CI uses public dummy credentials and does not upload binaries. Compile locally with private secrets before flashing. The native toolchain generated the initial USB image at `firmware/.esphome/build/orbdeck-test/build/firmware.factory.bin` and the OTA image at `firmware/.esphome/build/orbdeck-test/build/firmware.ota.bin`. For the first USB installation with ESPHome Web on Windows, select the factory image, not the OTA image, after making a complete backup.

## Backup before any upload

Use a spare unit. Identify the serial port, verify flash size with esptool and back up the entire flash before writing anything. A full backup can contain Wi-Fi credentials: keep it private. Do not erase flash or use the original firmware's OTA mechanism. The original partitions differ from ESPHome's standard OTA layout; perform the first installation over USB using the ESPHome-generated initial install image.

Example with esptool v5 in the local environment, assuming the device reports 4 MB:
```sh
esptool --chip esp32 --port /dev/ttyUSB0 flash-id
mkdir -p backups
esptool --chip esp32 --port /dev/ttyUSB0 read-flash 0 0x400000 backups/info-orbs-original.bin
```
Check the backup size and hash, then keep a second copy. Adjust size/port to match hardware. If USB passthrough in WSL is not available, use ESPHome Web or esptool on Windows for the USB step. To restore a verified matching full dump, use esptool write-flash at offset 0; never restore to a different device without checking compatibility.

Only after validation, compilation and backup:
```sh
esphome run firmware/orbdeck-test.yaml --device /dev/ttyUSB0
```

## Hardware bring-up: display startup and diagnostics

The first hardware test verified all five panel addresses, BGR order, required color inversion, Wi-Fi, encrypted API and an authenticated OTA upload. The unit reported ESP32 revision 3.1 and 4 MB flash. The OTA upload succeeded after retries and a switch to UDP; weak Wi-Fi and roaming were observed, but the root cause of the transfer timeouts is not established.

The next experimental build keeps the same register sequence from the pinned ESPHome GC9A01A model, but substitutes display-off for display-on. After the first complete redraw it enables each panel over the existing SPI device. There is no separate backlight GPIO on the original PCB. The new startup sequence was verified noise-free on one unit, with all five panels showing the image together. Both 20 MHz and 40 MHz worked in the test pattern; all three physical buttons reported presses. 40 MHz is now the default, with a 10 MHz fallback. Long-term stability and connected heap measurements are still pending. The pinned initialization table must be reviewed on ESPHome upgrades.

The SPI data rate is a substitution, so a conservative fallback does not require editing tracked files:

```sh
esphome -s display_data_rate 10MHz run firmware/orbdeck-test.yaml --device DEVICE_IP
```

To compare SPI speeds, use the same substitution with 20MHz or 40MHz. Compare the Full Redraw Duration sensor after pressing Redraw Displays. The duration includes drawing and SPI transfer, not just wire time. Full Redraw Duration also updates on face and brightness changes. Inspect Free Internal Heap, Minimum Free Internal Heap, Largest Free Internal Block, WiFi Signal and Uptime after the device has connected; these are diagnostic entities in Home Assistant and in the ESPHome logs. Heap sensors update every 30 seconds.

## Clock preview

The default configuration displays a procedural Nixie-style face (no external image downloads required), a seven-segment digital clock or the hardware test pattern. The original photographs are optional local build inputs, not redistributed in this repository. The upstream project license is AGPL-3.0, but separate artwork provenance has not been established. The generator downloads the pinned, hash-verified no-holes JPEG set directly from Info Orbs for local use, and converts each into a 256-color indexed image. With the new Nixie artwork present, the default stored size is 160x160, bilinearly interpolated to 240x240 on the display. Without it, the previous 240x240 stored size remains the default. Override with `--asset-size 160` or `--asset-size 240`; the latter may not fit with three sets. Each source tile is compressed with high-compression raw LZ4 or stored uncompressed if smaller. A bounded local decoder expands tiles on demand. The generator reports packed artwork size; verify actual application partition usage after compilation. RGB565 tiles are expanded once and streamed directly through the native MIPI SPI block API, interleaved across dirty panels in 12-line strips. The shared RGB565 tile, indexed tile and five palette tables use 9,760 bytes of static RAM in 160-pixel mode; no full-screen RGB565 cache is needed. The procedural fallback continues to use the normal display buffers. The local generated header and JPEGs are ignored by Git.

```sh
python -m pip install Pillow lz4
python tools/prepare_nixie_assets.py
esphome -s nixie_assets_header clock_assets_generated.h config firmware/orbdeck-test.yaml
esphome -s nixie_assets_header clock_assets_generated.h run firmware/orbdeck-test.yaml --device DEVICE_IP
```

If you have the optional locally supplied Nixie Styles package, extract it into the repository root. These additional artwork sets are not distributed in this repository. Both `assets/nixie/` (soft glow) and `assets/nixie-hd/` (detailed mesh) contain `0.png` through `9.png`, `colon_on.png` and `colon_off.png`. Re-run the generator before compiling. The three sets remain separate. The old Nixie option is renamed Nixie Info Orb at index 0; the new Nixie option is appended at index 4 and is the default for fresh installations. Digital, Test Pattern and Nixie HD retain their previous indices. Missing optional sets fall back to original artwork (or procedural fallback in the stub build). The generated images are local inputs and are not committed by this change.

Use the same substitution for every subsequent clock build with photos. Without it, the procedural fallback is used. CI continues to validate the no-download build. The optional generator caches verified JPEGs; no network access is needed on subsequent runs with a complete cache.

Time is synchronized through SNTP (ESPHome default NTP servers) and the Home Assistant native API time platform. Both update the same system clock and use the explicit configured timezone (override with `-s clock_timezone Europe/Berlin`). The API requests time on authenticated connection; SNTP remains independent if HA is unavailable. Sync logs report the source and milliseconds since boot. Faster initial time display was confirmed on one physical installation. Before the first valid time, the clock shows dashes. Both time synchronization callbacks request a clock refresh in addition to the 250 ms polling check. The center colon blinks once per second; only changed orbs redraw. The local clock keeps running after sync during temporary WLAN or HA loss. The 12h digital view shows AM/PM; the original-style Nixie view matches the upstream behavior without AM/PM. Brightness scales pixel colors, not the physical backlight.

Home Assistant: Clock Face (Nixie Info Orb / Digital / Test Pattern / Nixie HD / Nixie), Clock Format (24h / 12h), Clock Brightness (10–100%), Redraw Displays and the existing diagnostic sensors. The three persistent preferences are saved through ESPHome with a one-minute flash write interval. Left/right decrease/increase brightness; middle cycles faces. These preview button assignments may be revised as scene controls evolve.

Preview acceptance: check automatic first time display after power-on, time and DST, Nixie/digital/test switching, image orientation and colors, full redraw timing, connected heap, all button actions, preference restoration after at least one minute, and continued ticking after disconnecting Wi-Fi. Test both the procedural and locally generated asset build before release.

## Scene layers preview

Clock Face remains the persistent base selection. Effective Scene and Scene Layer report the actual display and active layer. Return to Default clears both transient layers without modifying the base. The newest request replaces the existing request within its own layer. A notification temporarily hides an override; both timers continue to run. No transient state is stored in flash.

Native Home Assistant actions (device name orbdeck-test):

```yaml
action: esphome.orbdeck_test_set_scene_override
data:
  face_name: Digital
  timeout_s: 30
```

Allowed face names: Nixie Info Orb, Digital, Test Pattern, Nixie HD, Nixie, Widgets. Timeout range: 0–86400 seconds; 0 means until cleared or rebooted.

```yaml
action: esphome.orbdeck_test_show_notification
data:
  message: DRUCK
  timeout_s: 10
```

Notifications accept 1–5 ASCII letters, digits, spaces, !, - or ?. Lowercase becomes uppercase; shorter messages are centered. Timeout range: 1–300 seconds. Invalid requests log a warning and leave the prior state unchanged. Actions `esphome.orbdeck_test_clear_scene_override` and `esphome.orbdeck_test_dismiss_notification` take no arguments. Verify the actual action names in Home Assistant if the device has a different name. The text font is procedural, with no added image assets.

Host-only state tests (no ESPHome or hardware needed):

```sh
g++ -std=c++17 -Wall -Wextra -pedantic tests/scene_state_test.cpp -o /tmp/orbdeck-scene-test
/tmp/orbdeck-scene-test
```

Hardware acceptance: all nine initial scene checks were confirmed by the user on commit e304ee0 (notification, expiry, override, priority, return to override, manual clear, effective scene, layer, reboot restoration). Repeat after changes as needed. Start with Nixie as the base, override Digital for 30 seconds, then show DRUCK for 10 seconds. Confirm notification -> Digital (if still active) -> Nixie. Change base while an override is active; confirm the newly selected base returns. Test Return to Default and reboot during a notification. Verify new action discovery and memory/flash usage. The initial scene-layer tests (notification, expiry, priority, manual return, effective scene/layer and reboot) were reported successful on one device.

## Five-slot widgets preview

Slots 1–5 run left to right. Push values with the native HA action:

```yaml
action: esphome.orbdeck_test_set_widget
data:
  slot: 1
  label: TEMP
  value: "21.5"
  unit: "°C"
  progress: -1
  color: teal
  ttl_s: 120
```

All fields are required. Label: 1–10 characters; value: 1–8 characters; unit: 0–7 characters. ASCII letters, numbers, spaces, . , % / + - ! ? : and the UTF-8 degree sign (°) are accepted. Lowercase becomes uppercase. Limits count display glyphs, not UTF-8 bytes. Use °C or °F for temperatures. Additional glyphs: Ä Ö Ü ß µ (also Greek μ), ² ³ and ₂. Lowercase ASCII is displayed uppercase, including unit letters. Other Unicode characters are rejected. Progress: -1 hides bar, 0–100 displays a percentage bar. Colors: teal, green, amber, red, blue, white (lowercase). TTL: 1–86400 seconds, renewed by every valid push. Identical values do not redraw. Stale values show -- / STALE and hide the bar. Unconfigured slots show NO DATA. Invalid pushes leave prior data intact. Clear a slot with esphome.orbdeck_test_clear_widget and slot: 1–5.

Additional types use `esphome.orbdeck_test_set_widget_style` with the same fields as set_widget plus `kind: sensor | gauge | progress | status`. Gauge and progress require progress 0–100; status uses the accent color and a dot, with progress -1 recommended. Existing set_widget calls remain unchanged.

```yaml
action: esphome.orbdeck_test_set_widget_style
data:
  slot: 2
  kind: gauge
  label: CO₂
  value: "826"
  unit: ppm
  progress: 41
  color: green
  ttl_s: 120
```

Graph values and history are supplied by HA; no onboard history database. Pass 2–32 equally spaced, oldest-first integer samples normalized to 0–100 over a chosen fixed range. The displayed value and unit are independent of normalized points.

```yaml
action: esphome.orbdeck_test_set_graph_widget
data:
  slot: 5
  label: TEMP
  value: "21.5"
  unit: "°C"
  color: teal
  ttl_s: 120
  samples: [20, 25, 30, 45, 37, 52, 48, 62, 70, 65]
```

All styles share stale-state behavior, and identical sample arrays do not cause redraws. Each widget reserves separate vertical text bands before fitting glyphs to both the available width and height. This preserves the value scale of the first five hardware examples while leaving gaps between labels, values, units and bottom graphics. Both new actions are compatible with existing scene priorities. The manual examples use illustrative data; HA-side history acquisition and entity bindings are implemented in the companion; use its UI for normal configuration.

Activate the widgets through the existing action:
```yaml
action: esphome.orbdeck_test_set_scene_override
data:
  face_name: Widgets
  timeout_s: 60
```

Widgets are an override only; the saved clock is unchanged. Notifications can interrupt them and then return if the override is still active. Data stays in RAM when leaving the scene and is cleared by reboot; timeout and stale checks continue while hidden. Home Assistant must push values periodically; the experimental [HA companion](home-assistant.md) stores per-slot entity bindings and supplies those updates. No arbitrary ESP32-side entity subscriptions are implemented.

Host test:
```sh
g++ -std=c++17 -Wall -Wextra -pedantic tests/widget_state_test.cpp -o /tmp/orbdeck-widget-test
/tmp/orbdeck-widget-test
g++ -std=c++17 -Wall -Wextra -pedantic tests/widget_layout_test.cpp -o /tmp/orbdeck-layout-test
/tmp/orbdeck-layout-test
```

## Acceptance criteria

- With Test Pattern selected, cold boot and reset: all five screens show colors (red, green, blue, amber, purple) and 1–5 white dots respectively; no blank panel or duplicated pattern.
- Test redraw from Home Assistant and confirm all panels remain independent.
- Three physical buttons report correct states/labels; note inverted installation if applicable.
- Logs show no display allocation errors, boot loops or watchdog resets; record free internal heap and Wi-Fi/HA connectivity.
- Disconnect HA and Wi-Fi and verify device does not reboot repeatedly. Reconnect and verify control resumes.
- Only after a successful USB install test the authenticated OTA path.
- Record ESPHome version, board, detected flash size, logs and observed display orientation. No real secrets in issues.

## RGB and disabled-display firmware preview (beta 5)

Existing color arguments accept the original names or `#RRGGBB` (case-insensitive hex). The renderer applies normal brightness scaling and RGB565 quantization. `set_empty_widget` accepts `slot` (1–5), `mode` (`blank`, `no_data`, `disabled`, `custom`), `empty_text` (custom up to eight supported glyphs; otherwise ignored), and `ttl_s` (1–86400). State is volatile; expiry displays NO DATA. Blank means black pixels, not backlight power-off. The new action also identifies firmware supporting RGB. Recompile with the existing generated Nixie header substitution to preserve local images. Initial host tests passed; the reserved ESPHome action parameter `text` was renamed to `empty_text`. Retesting and pinned firmware compilation/physical validation are pending.
