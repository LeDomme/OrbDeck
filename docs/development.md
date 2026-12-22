# Development and hardware bring-up

## Recommended end-user installation

The [ESPHome Device Builder guide](device-builder.md) describes a fresh-installation remote package for building and flashing a blank compatible ESP32 in the HA browser. No preliminary firmware or fixed IP is needed. The shared `firmware/orbdeck-core.yaml` contains no credential references; the Device Builder YAML retains its own network/API/OTA configuration. The CLI `firmware/orbdeck-test.yaml` wrapper includes the same core locally and preserves the existing secret names and command-line substitutions. The automatic artwork path is the new default, with custom generated headers still supported as an explicit override. The initial procedural Device Builder build and flash were confirmed; artwork-enabled compilation and display were subsequently confirmed on one device; OTA was confirmed; exact build statistics were not supplied.

## Toolchain (contributors and advanced recovery only)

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

## Manual CI regression and firmware size check

Open [GitHub Actions — Validate OrbDeck](https://github.com/LeDomme/OrbDeck/actions/workflows/validate.yml), select **Run workflow**, choose the branch to test, and leave the compile option off for host regression and ESPHome configuration validation only. Enable **Compile complete firmware (including clock artwork)** for a release candidate or firmware change. The workflow uses the version-pinned ESPHome image, Node.js 22, and the runner's C++ compiler. Checkout and setup-node are pinned to verified upstream commit SHAs; Dependabot maintains the pins. Container tags are version-pinned, not immutable image digests. It runs all discovered Python, frontend JavaScript and C++ host tests, including artwork tests with Pillow available. No scheduled builds or downloadable firmware artifacts are created by this workflow. GitHub CodeQL and Dependabot operate separately.

The optional build overrides the CLI stub with `clock_assets_auto.h`, matching the Device Builder artwork configuration. The build summary reports static RAM/flash when emitted by ESPHome and the exact OTA image size checked against both generated OTA application partitions (1,835,008 bytes each). A missing or oversized image or changed OTA slot size fails the check. The factory image is not used for this comparison. Hardware rendering, connected heap, migration and reconnect behavior still require separate acceptance. On 2026-12-15, [CI run 49645748188](https://github.com/LeDomme/OrbDeck/actions/runs/49645748188) passed on `3244c1f3496e64e08419e3ccb38befef02885c56`: 125 Python tests (no skips), JavaScript syntax and all three frontend test programs, all ten C++ host test programs, ESPHome 2026.11.0 config validation and full artwork compilation. Static DRAM 62,884/180,736 B; reported flash 1,719,843/1,835,008 B. Actual OTA image 1,719,952 B, both slots 1,835,008 B each, 115,056 B remaining (93.73% used). Hardware acceptance and runtime heap remain separate. GitHub emitted an action runtime deprecation warning for checkout/setup-node v4; review action versions during stabilization.

## Repository secret checks

The manual validation workflow checks all reachable branches and tags fetched by Git using Gitleaks v8.30.1 before running host tests. It uses read-only repository access, no persisted checkout credentials, and no scanner network access after the image is pulled. Raw scanner logs and reports are never published or uploaded; only the rule ID, commit SHA and line number of possible findings are printed. A failed or incomplete scan fails validation. A passing scan is not proof that no private data has ever been committed: unsupported secrets, binary contents, Git author metadata, and unreachable or unfetched refs may not be detected.

To reproduce the scan locally from a complete clone, first run `git fetch --all --tags` and then:

```bash
docker run --rm -v "$PWD:/repo:ro" ghcr.io/gitleaks/gitleaks:v8.30.1 \
  git --redact=100 --no-banner --ignore-gitleaks-allow \
  --gitleaks-ignore-path=/repo/.gitleaksignore \
  --log-opts="--all --full-history -m" /repo
```

Do not paste findings or diagnostic reports into public issues. Review possible false positives against the actual commit privately; add only narrowly justified exceptions if needed. The two fingerprint exceptions cover the deterministic CI-only ESPHome example value introduced in d4ad8630 and a public Git object ID in a historical roadmap entry. No entire file or detection rule is excluded. If a real credential was exposed, revoke or rotate it first. Do not rewrite history without owner approval. See [SECURITY.md](../SECURITY.md).

Dependabot version updates are limited to monthly grouped GitHub Actions proposals. ESPHome remains deliberately pinned; any ESPHome version change requires coordinated updates of requirements, the CI image and a complete artwork build with the OTA partition check. Dependabot security updates are separate and must also be reviewed before merging.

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

The Device Builder core package defaults to automatic artwork preparation. The local external build component `firmware/orbdeck_components/orbdeck_nixie_assets` uses ESPHome's bundled Pillow dependency and a dependency-free raw LZ4 encoder. Beta 13 no longer downloads or embeds original Info Orbs JPEGs; beta 15 removes the legacy face option. The four project-generated PNG sets must be present in the package checkout; see [artwork sources](../assets/README.md). No runtime artwork download or manual Python installation is needed. The build component generates C++ declarations after the user headers and before setup. All 48 glyphs store 160 × 160 indexed pixels with 256-color palettes; 12-line tiles are expanded and bilinearly interpolated to 240 × 240 RGB565 on demand, retaining the existing renderer and shared 9,760-byte static tile storage. The encoder stores a raw tile when compression would not help. It reports packed bytes; check actual image/partition size after compilation.

The standalone CLI wrapper defaults to the procedural baseline for existing CI. To use the same automatic artwork path as Device Builder:

```sh
esphome -s nixie_assets_header clock_assets_auto.h compile firmware/orbdeck-test.yaml
```

To deliberately build without photographs, set `nixie_assets_header: clock_assets_stub.h`. To preserve a custom local header, the standalone generator remains available:

```sh
python tools/prepare_nixie_assets.py --asset-size 160
esphome -s nixie_assets_header clock_assets_generated.h compile firmware/orbdeck-test.yaml
```

The generated header and any historical original JPEG cache remain ignored by Git. The two generated Nixie faces are unchanged. Beta 15 removes the legacy option and migrates saved select indices to stable render IDs. The four generated sets comprise 48 PNGs, each 240 × 240 pixels. Automatic build-time conversion and graphics on the device were confirmed using the package at revision `ad4232e`; exact partition usage and individual face regression checks remain to be documented.

Time is synchronized through SNTP (ESPHome default NTP servers) and the Home Assistant native API time platform. Both update the same system clock and use the explicit configured timezone (override with `-s clock_timezone Europe/Berlin`). The API requests time on authenticated connection; SNTP remains independent if HA is unavailable. Sync logs report the source and milliseconds since boot. Faster initial time display was confirmed on one physical installation. Before the first valid time, the clock shows dashes. Both time synchronization callbacks request a clock refresh in addition to the 250 ms polling check. The center colon blinks once per second; only changed orbs redraw. The local clock keeps running after sync during temporary WLAN or HA loss. The 12h digital view shows AM/PM; the original-style Nixie view matches the upstream behavior without AM/PM. Brightness scales pixel colors, not the physical backlight.

Home Assistant: Clock Face (Digital / Test Pattern / Nixie HD / Nixie / Digital Glow / VFD / Retro LED in beta 16), Clock Format (24h / 12h), Clock Brightness (10–100%), Redraw Displays and the existing diagnostic sensors. The three persistent preferences are saved through ESPHome with a one-minute flash write interval. Left/right decrease/increase brightness; middle cycles faces. These preview button assignments may be revised as scene controls evolve.

Preview acceptance: check automatic first time display after power-on, time and DST, Nixie/digital/test switching, image orientation and colors, full redraw timing, connected heap, all button actions, preference restoration after at least one minute, and continued ticking after disconnecting Wi-Fi. Test both the procedural and locally generated asset build before release.

## Scene layers preview

Historical initial scene-layer API (superseded for notifications by 0.6.0 beta 6; see the current Unified Notification System section below). Clock Face remains the persistent base selection. Effective Scene and Scene Layer report the actual display and active layer. Return to Default clears both transient layers without modifying the base. The newest request replaces the existing request within its own layer. A notification temporarily hides an override; both timers continue to run. No transient state is stored in flash.

Native Home Assistant actions (device name orbdeck-test):

```yaml
action: esphome.orbdeck_test_set_scene_override
data:
  face_name: Digital
  timeout_s: 30
```

Allowed face names: Digital, Test Pattern, Nixie HD, Nixie, Digital Glow, VFD, Retro LED, Widgets (beta 16 firmware). Timeout range: 0–86400 seconds; 0 means until cleared or rebooted.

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

- From beta 21, press the native Display Test diagnostic button after boot: all five screens show colors (red, green, blue, amber, purple) and 1–5 white dots respectively for 30 seconds; no blank panel or duplicated pattern.
- Test redraw from Home Assistant and confirm all panels remain independent.
- Three physical buttons report correct states/labels; note inverted installation if applicable.
- Logs show no display allocation errors, boot loops or watchdog resets; record free internal heap and Wi-Fi/HA connectivity.
- Disconnect HA and Wi-Fi and verify device does not reboot repeatedly. Reconnect and verify control resumes.
- Only after a successful USB install test the authenticated OTA path.
- Record ESPHome version, board, detected flash size, logs and observed display orientation. No real secrets in issues.

## RGB and disabled-display firmware preview (beta 5)

Existing color arguments accept the original names or `#RRGGBB` (case-insensitive hex). The renderer applies normal brightness scaling and RGB565 quantization. `set_empty_widget` accepts `slot` (1–5), `mode` (`blank`, `no_data`, `disabled`, `custom`), `empty_text` (custom up to eight supported glyphs; otherwise ignored), and `ttl_s` (1–86400). State is volatile; expiry displays NO DATA. Blank means black pixels, not backlight power-off. The new action also identifies firmware supporting RGB. Recompile with the existing generated Nixie header substitution to preserve local images. Initial host tests passed; the reserved ESPHome action parameter `text` was renamed to `empty_text`. Retesting and pinned firmware compilation/physical validation are pending.


## Complete widget scene action (beta 7)

`set_widget_scene` takes five entries in each of `widget_kinds`, `widget_labels`, `widget_values`, `widget_units`, `widget_colors`, `widget_progress`, and `widget_counts`, plus a flattened `widget_samples` array (up to 160 normalized points), `ttl_s` and a positive `timeout_s`. Kinds are sensor, gauge, progress, status, graph, clear, or empty:MODE. Empty values use the existing empty-text contract. Counts are zero outside graph slots. Validation uses a copy of the existing WidgetState; a malformed batch changes nothing. A successful batch replaces the five logical slots and sets the Widgets override before one render pass. Physical panels are still updated sequentially. Host tests and pinned firmware compilation are required before hardware validation.


## Procedural VFD face (beta 9)

The original five clock select indices remain unchanged. VFD is appended at select index 5 and mapped to render face 7, preserving transient IDs 5 and 6. The renderer uses fixed beveled segment geometry in `firmware/clock_vfd.h`, four brightness-scaled colors and a three-layer colon. No PNG, additional framebuffer or heap allocation is needed by the VFD geometry. Run the existing scene-state test plus `g++ -std=c++17 -Wall -Wextra -pedantic tests/clock_vfd_test.cpp -o /tmp/orbdeck-vfd-test && /tmp/orbdeck-vfd-test`. Verify the pinned ESPHome build, application partition usage and heap diagnostics on hardware. Check 12/24-hour time, brightness, blank leading digit, notifications, temporary override, rotation and return to existing faces. Physical performance and appearance remain unverified.


## Segmented glass VFD (beta 10)

The original beta 9 renderer remains unchanged at select index 5 (Digital Glow, render ID 7). The new VFD uses index 6, render ID 8. `clock_vfd_segment.h` renders fixed tapered electrode polygons using integer scanline fills. Numeric masks illuminate the normal outer segments and both center halves together; six internal electrodes remain visibly inactive. Run `g++ -std=c++17 -Wall -Wextra -pedantic tests/clock_vfd_segment_test.cpp -o /tmp/orbdeck-vfd-segment-test && /tmp/orbdeck-vfd-segment-test` in addition to the earlier host tests. Verify firmware compilation, flash, heap, render duration, brightness and physical appearance. Update explicit legacy VFD automation names to Digital Glow if desired.


## VFD artwork (beta 11)

The approved AI-generated artwork is normalized to twelve 240 × 240 PNGs in `assets/vfd/`. The same indexed LZ4 renderer prepares all 48 current clock glyphs at 160 × 160 for automatic builds. VFD uses render face 8 without changing select indices. The generated header defines `ORBDECK_HAS_VFD_ARTWORK` only when the complete set is available. The old stub and custom headers remain compatible; local builds lacking VFD assets use procedural rendering. Blank/dash glyphs and the AM/PM center display use procedural rendering. Automatic builds reject incomplete or missing VFD sources. Confirm the reported packed bytes, full application partition usage and physical appearance before release.


## VFD Matrix (beta 12)

Historical experiment: VFD Matrix used select index 7 and render ID 9 with twelve source PNGs. The tester rejected its physical appearance, and beta 14 removes the face and its source assets. Remaining select indices are unchanged; invalid old indices fall back to Nixie in the scene resolver.


## Flash reduction (beta 13)

The beta 12 build with ESPHome 2026.11.2 reached 2,070,167 bytes (before binary padding) and failed the application partition check; packed artwork was 1,237,319 bytes. Remove the twelve original upstream JPEGs from automatic and standalone generation, retaining face 0 as a procedural legacy selection. The four project PNG sets, 160-pixel encoding, GPIO wiring and OTA partition layout remain unchanged. No upstream artwork download is needed. Verify the new binary fits the existing partition before OTA; actual savings were not reported. The tester viewed VFD Matrix on hardware and requested its removal.


## Remove experimental matrix face (beta 14)

Remove the twelve matrix PNGs, generated arrays, procedural matrix fallback and native select option. Keep the existing 160-pixel encoding and three approved artwork sets, yielding 36 source glyphs. Retain the procedural legacy Nixie and Test Pattern. Choose a remaining base face before updating; replace any rotation step or automation naming VFD Matrix. Verify the complete firmware build and flash usage before release.


## Stable clock preference (beta 15)

Remove the legacy Nixie Info Orb select option and reject its old override name. Use the existing entity name and a versioned ESPHome entity preference to save the stable render ID instead of the visible index. At boot, after select setup, load the new preference or migrate the old unversioned `size_t` index. Removed/invalid indices select Nixie. The preference write interval remains one minute. Host tests cover the index mapping; verify first OTA migration, selection persistence after reboot and the middle button on hardware. Older firmware still uses the old preference, so a rollback may restore its previous selection.


## Retro LED (beta 16)

Append Retro LED at visible index 6 with stable render ID 10; ID 9 remains reserved for the removed matrix experiment. The old index migration remains unchanged. Twelve aligned 240 × 240 source PNGs under `assets/retro-led/` use the existing 160-pixel LZ4 pipeline; automatic builds require the full set. The procedural red fallback handles special glyphs, AM/PM and custom headers without artwork. Confirm the application partition fit before OTA, then verify appearance, brightness, persistence and scene transitions on hardware.


## Automatic night mode (beta 17)

The native template switch, time inputs and number restore their configuration using ESPHome preferences. The default is disabled, 22:00–07:00, 30% night limit (1–100%). Normal brightness keeps its existing 10–100% range. The pure helper in `firmware/night_mode.h` evaluates local seconds-of-day on each existing render pass; no transition writes or timers. An invalid wall clock or equal endpoints returns normal brightness. The effective value is shared by all faces and scene layers and uses existing dirty detection. Diagnostics publish only when their state changes.

Host test (passed during development):

```sh
g++ -std=c++17 -Wall -Wextra -pedantic tests/night_mode_test.cpp -o /tmp/orbdeck-night-test
/tmp/orbdeck-night-test
```

Physical acceptance: choose a window covering the current time, enable night mode, verify the active state and effective brightness, test all scene layers, then set the end time just ahead and observe restoration at the boundary. Test equal endpoints, overnight interval, disabled mode, manual normal/night setting changes, restart after the one-minute preference interval, and continued operation after Wi-Fi/HA disconnect. Record app partition size, actual binary size, connected/minimum heap and redraw timing. See the reported acceptance results below; comprehensive stabilization remains a separate milestone.

Beta 17 initial hardware feedback: native entities, dimming, normal brightness restoration and dimmed widgets/notifications confirmed by the tester. The night brightness was reported to revert after restart; elapsed time between the change and restart is unknown. The native number uses ESPHome's persisted preference; pending saves are flushed at the existing one-minute interval. Retest a nondefault value after two minutes before changing the persistence mechanism. The initial 10% was too dark on hardware; the default and invalid-value fallback are now 30%, without overwriting existing saved preferences. Updated pure C++ schedule/brightness tests passed locally. The initial build ran on hardware; exact application partition usage and offline behavior remain unverified. Snapshot at uptime 125 s: free internal heap 105112 B, minimum free internal heap 91592 B, largest free block 90112 B, full redraw 305 ms, Wi-Fi -70 dBm. This is not a long-term stability measurement.

Additional beta 17 acceptance: the tester confirmed the night mode works with the OrbDeck Wi-Fi connection blocked. The successful build summary reported flash 1760391/1835008 B (95.9%, 74617 B reported margin before possible binary padding) and static DRAM 59804/180736 B (33.1%). The exact build revision was not shown in the screenshot. The owner agreed to retain the 60-second preference flush interval. The tester subsequently confirmed that night brightness persistence works. The initial persistence concern is resolved for feature acceptance; retain the existing interval. Keep the existing OTA partition layout and monitor flash usage on subsequent builds.

Beta 17 feature acceptance completed on owner feedback. Remaining broad regression and installation checks stay in the stabilization milestone; the next planned feature is configurable buttons.


## Configurable physical buttons (beta 18)

The existing GPIOs and 35 ms debounce are unchanged. `firmware/button_controls.h` records a press only after render initialization, classifies release using unsigned elapsed milliseconds (long >= 800 ms), and disarms immediately. No repeating action or second short action follows a long press. Six native selects persist their indices; the `ButtonAction` ordering is append-only. A single dispatcher validates button numbers 1–3, reads the selected action and operates existing native entities or scene layers. The remote action `press_configured_button` uses that same dispatcher. Raw GPIO binary sensors are unchanged; remote execution does not toggle them. The 60-second preference flush interval remains unchanged.

Host test (passed during development):

```sh
g++ -std=c++17 -Wall -Wextra -pedantic tests/button_controls_test.cpp -o /tmp/orbdeck-button-test
/tmp/orbdeck-button-test
```

Physical acceptance: verify default short actions, independently remap all six bindings, check short/long boundary and one execution per release, test previous/next wrap, brightness limits and active night cap, format toggle, redraw, separate scene/notification clearing, persistence after waiting at least one minute, and local operation with Wi-Fi blocked. Exercise the remote action with both press types and invalid button numbers. Local clearing does not cancel HA rotation. Record flash/app partition size and runtime heap; beta 17 had only 74617 reported flash bytes of headroom. The owner subsequently confirmed all nine user-facing acceptance checklist items on physical hardware (native configuration, defaults, short/long remapping, no duplicate execution, remote execution, persistence, offline control and memory check). Runtime snapshot at uptime 34 s: free internal heap 105480 B, minimum free internal heap 94292 B, largest free block 102400 B, full redraw 308 ms and Wi-Fi -70 dBm. This is not a long-term measurement and is not directly comparable to beta 17 at a different uptime. The beta 18 numeric flash build summary was not captured; the owner deferred it to beta 19. Detailed edge-case regression and stabilization checks remain separate.


## Configurable clock colors (beta 19)

Native RGB lights share a no-op float output. Their state, color and intensity use ESPHome's standard light preferences (60-second flush interval); off is an original-palette selector rather than display power. Only Digital (render ID 1) and Digital Glow (render ID 7) use these colors. The pure palette helpers in `firmware/clock_colors.h` keep original RGB bytes intact and derive custom inactive/halo/glow colors using integer scaling. The existing render snapshot includes the active color and triggers dirty redraws on change; artwork and other scene layers remain unchanged. No extra image data or display buffers.

Host test (passed during development):

```sh
g++ -std=c++17 -Wall -Wextra -pedantic tests/clock_colors_test.cpp -o /tmp/orbdeck-color-test
/tmp/orbdeck-color-test
```

Physical acceptance: verify two native RGB controls appear; choose distinct colors and check digits, colon and AM/PM in each face. Check global brightness and night limit, off restores exact original colors, independent settings survive restart after 60 seconds, and configured colors work without HA/Wi-Fi. Verify artwork, Test Pattern, widgets and notifications retain their colors. Check that changing the inactive face does not redraw the current face. Record flash and heap: beta 17 had 74617 reported flash bytes free; beta 18 exact flash summary was not captured. The owner deferred that measurement to this build. See the acceptance evidence below; comprehensive stabilization remains separate.

Beta 19 acceptance: the owner completed all ten feature checklist items and supplied the build summary: flash 1775239/1835008 B (96.7%; 59769 B reported margin before possible binary padding), static DRAM 60660/180736 B (33.6%). Compared with beta 17, the combined change across beta 18 and 19 is +14848 B flash and +856 B static DRAM. No separate beta 18 flash measurement or beta 19 runtime heap snapshot was supplied. Feature acceptance is complete; retain the OTA partition layout and monitor future builds. Detailed edge-case regression and long-term stability remain in the stabilization milestone.


## Configurable colon (beta 20)

The native Clock Colon configuration select persists the append-only mode index. The pure helper in `firmware/clock_colon.h` selects the existing lit/dim glyph or the new hidden glyph (14). The existing artwork renderer rejects glyph indices >= 12 after its legacy blank-digit mapping; hidden therefore falls back to procedural rendering. All four procedural center-panel branches skip dots for the hidden glyph, keeping AM/PM where supported. Unsynchronized time keeps the previous dim colon unless Off is selected. Test Pattern, notification and widget frames do not use the mode. No new artwork or display buffers, and no new periodic flash writes. Steady and Off prevent second-driven center redraws when content is unchanged.

Host test (passed during development):

```sh
g++ -std=c++17 -Wall -Wextra -pedantic tests/clock_colon_test.cpp -o /tmp/orbdeck-colon-test
/tmp/orbdeck-colon-test
```

Physical acceptance: check all three modes on each of the six clock faces; Off must hide even dim dots. Check supported AM/PM in 12h mode, switching to 24h, brightness and night mode, custom Digital colors, scene override and return, notifications and Test Pattern. Verify persistence after 60 seconds and offline operation. Record flash and runtime heap; beta 19 reported 59769 bytes of partition headroom before possible padding. See the beta 20 acceptance results below; comprehensive stabilization remains separate.

Beta 20 acceptance: the owner confirmed all ten feature checklist items and supplied build memory figures: flash 1775571/1835008 B (96.8%; 59437 B reported headroom before possible padding), static DRAM 60716/180736 B (33.6%). Compared with beta 19, the increase is 332 B flash and 56 B static DRAM. Runtime heap and long-term stability were not measured for this revision. All planned 0.4.0 functional additions are accepted. Proceed to the stabilization gate in the roadmap without expanding feature scope; stable release still requires completion or explicit deferral of outstanding acceptance checks and owner approval.


## Display diagnostics cleanup (beta 21)

The base select now contains six clock designs; Test Pattern keeps stable render ID 2 and the existing API override name. Stable persisted clock IDs are unchanged, with ID 2 normalized to Nixie. The older index migration uses an explicit historical lookup rather than the compacted menu. The new native diagnostic button activates the existing override for 30 seconds; it can be canceled with Return to Default, does not alter the base face and replaces an existing override. Notifications retain priority; stop HA rotation for an uninterrupted test. No new artwork or buffer. The extended scene-state host test covers mappings, legacy compatibility, expiry, cancellation and rollover. The owner confirmed all five beta 21 smoke-test items and a successful build: flash 1775839/1835008 B (96.8%, 59169 B reported headroom before padding), static DRAM 60740/180736 B (33.6%). Runtime heap was not supplied. The final release preparation changes metadata and docs, not firmware source; the owner subsequently reported the full host regression passing on the release checkout. The owner approved deferring extended endurance, blank-device and multi-device validation and exhaustive migration/reconnect checks; do not mark those as passed.

## Stable 0.4.0 release acceptance

The owner ran the complete host regression suite on `8734fc311920053013015f58cd79a6703d40c5d9`: 58 Python tests passed, both JavaScript scripts passed (preview geometry, font, RGB565, widget raster, rotation ordering, Recorder cache/fallback and colors), and all nine C++ test programs completed successfully. Expected simulated fallback/error logs did not cause test failures. The owner published [v0.4.0](https://github.com/LeDomme/OrbDeck/releases/tag/v0.4.0). Firmware source is unchanged from the accepted beta 21. Previously deferred validation remains outstanding; no additional physical tests are claimed.


## 0.5.0 beta 1 — Lossless artwork compression

The build-time encoder now compares the original eight-candidate greedy LZ4 parse against a deeper 32-candidate search with one-byte lazy parsing. It retains the smaller valid standard block; existing raw fallback, indexed pixels, palette, source resolution and C++ decoder remain unchanged. No new dependencies, runtime RAM or GPIO changes. Measure the complete four-set artwork before flashing:

```sh
python3 firmware/orbdeck_components/orbdeck_nixie_assets/prepare.py --compare-compression
````

This read-only comparison requires Pillow (already used by ESPHome). It prints exact packed data bytes for both encoders and does not write a header. Actual linked flash size may differ due to alignment. Host codec tests cover roundtrips, determinism and non-increasing compressed size; actual all-artwork measurements and device build/appearance checks remain pending.

Beta 1 owner build/install report: flash 1769007/1835008 B (96.4%, 66001 B reported margin); static DRAM 60740/180736 B, unchanged from 0.4.0. Flash reduction is 6832 B. Separate complete-artwork comparison and appearance confirmation were not supplied.

## 0.5.0 beta 2 — Larger artwork compression blocks

Store 24 output lines per independently compressed block rather than 12. The indexed decode buffer grows from 1440 to 2720 B at the default 160x160 source size (+1280 B). The 5760-byte RGB565 transfer buffer and 12-line SPI calls are unchanged. Each decoded block is rendered in two strips; bilinear interpolation uses the same absolute output coordinates and overlapping source row. At 240x240 the direct-index path offsets the second strip within the decoded block. No source PNG, quantization, palette, display resolution, or partition changes.

Offline comparison using the available 24 VFD and Retro LED source PNGs and beta 1 encoder: VFD 184594 -> 170806 B; Retro LED 193174 -> 178519 B; combined 28443 B packed savings. This is a partial artwork measurement, not linked firmware size. Run the existing --compare-compression command for all four sets; it now reports stable, beta 1 and beta 2 packed totals. Verify firmware size, all artwork faces and redraw timing on hardware. Host geometry checks are included; full firmware build remains pending.


Beta 2 owner acceptance: all-48 packed comparison 921596 / 914765 / 850163 B (stable / beta 1 / beta 2), 64602 B saved versus beta 1. Owner flashed firmware and accepted appearance. Flash 1704463/1835008 B (92.9%, 130545 B margin before padding), static DRAM 62020/180736 B (34.3%). Stop artwork changes for now.

## 0.5.0 beta 3 — Current weather

The Weather widget reads a HA weather entity's current condition, temperature and temperature_unit. The existing bounded progress field encodes condition ID 0–14 for this kind only. The dedicated set_weather_widget action is a capability marker with the same payload as styled widgets; older firmware receives a plain sensor fallback. Atomic scenes reuse the existing schema. Firmware and editor use original procedural icons, bounded text and existing TTL/brightness; no artwork arrays. Forecast retrieval is the next weather task after acceptance. Run host regression, build and test with a real weather entity, including missing temperature, unavailable state, and rotation.

## 0.5.0 beta 4 — Weather spacing refinement

The owner reported current weather working and requested more separation between temperature and unit. Move WEATHER_UNIT from [185,204) to [191,210) in both renderers, leaving icon, label, value, font and data contracts unchanged. Extend layout tests to cover weather bands and enforce a seven-pixel minimum band gap. Final build, memory report and appearance verification remain pending.

Beta 4 owner acceptance: the revised temperature/unit spacing was confirmed satisfactory; no new memory or complete regression output was supplied.

## 0.5.0 beta 5 — Daily weather forecasts

The existing weather slot protocol and beta 4 firmware are unchanged. Add optional weather_period (absent/current remains backward compatible). Today, tomorrow and day_after use the HA weather.get_forecasts daily response, selected by local calendar date rather than list offset. The returned temperature is used as supplied (daily high when templow is present); missing dates/temperature/conditions show NO DATA. A shared bounded 32-entry HA cache stores at most three dates per entity, refreshes successful results after 600 seconds and failures after 60 seconds, and deduplicates up to five concurrent requests. Calls time out after four seconds; forecast prefetch for an active refresh is concurrent across distinct sources. The admin editor forecast endpoint uses the same cache, polling at most once per minute for each active draft entity. No network calls originate from the ESP32. Host regression and actual HA provider tests remain pending.

Beta 5 owner acceptance: daily forecast functionality confirmed; no detailed test output or individual rotation/failure checks supplied.

## 0.5.0 beta 6 — Date widget

Date is a companion-only scene kind without an entity subscription. The dispatcher takes a single HA-local calendar date per refresh via ZoneInfo, formats weekday, DD.MM. and year, and sends the existing sensor payload with progress -1; atomic scenes use the same sensor kind. Auto weekday language uses the configured HA language (German, otherwise English); explicit en/de overrides are available. The editor uses Intl.DateTimeFormat in the HA timezone and the same weekday names, with the existing sensor raster. Only language and accent are stored; the current date is generated, not persisted. HA heartbeat renews TTL and updates at midnight on the next refresh. Existing firmware stale handling applies when HA is disconnected. No ESP32 changes, dependencies, or extra entity required. Tests cover no-entity configuration, dispatch, batch and timezone preview; host execution and actual device acceptance pending.

Beta 6 initial owner regression: all 68 Python tests passed. The frontend date assertion failed only because the existing named-color helper returns lowercase hex; the assertion now normalizes letter case while preserving the exact RGB value check. No runtime code changed. Full frontend rerun and device acceptance remain pending.

Beta 6 owner acceptance: all 68 Python tests passed on the initial run; the date preview hex-case assertion was corrected without runtime changes. The owner subsequently confirmed functionality; detailed frontend rerun output was not supplied.

## 0.5.0 beta 7 — Calendar event widget

Calendar slots use the existing HA entity subscription and sensor payload. Read only the single event exposed by the calendar entity via message/start_time/all_day. Use a ten-glyph title or optional fixed label, HH:MM (ALL DAY for date-only or all-day events), and DD.MM. Offset-aware timed starts convert to the configured HA timezone; naive timestamps and all-day dates remain local. Missing/unavailable/invalid starts produce NO DATA or a clear on legacy firmware. The browser mirrors formatting using Intl and existing raster; calendar event text is never persisted in OrbDeck configuration or forwarded with descriptions/locations. Source integration refresh cadence and single-event limitations apply; no separate calendar.get_events calls. Host and device validation pending.

Beta 7 owner feedback: calendar event time and date render on the preview and device; long titles are cut abruptly. Small preview text looks pixelated at overview scale but acceptable zoomed and on device. Owner requested ellipsis and optional custom title.

## 0.5.0 beta 8 — Calendar title refinement

Calendar titles preserve up to ten normalized glyphs; longer titles reserve the last cell for U+2026. A dedicated internal 0x81 glyph and its UTF-8 decoder extend the existing 5x7 bitmap font to 55 glyphs. The set_calendar_widget action indicates firmware support; older devices receive seven glyphs plus three ASCII periods, retaining the same sensor kind and atomic scene contract. The existing label field is retained as Custom title (optional); blank or whitespace follows the event title. Browser preview models the latest firmware font. Other widget text truncation, layout, storage and clock faces are unchanged. Host tests and firmware compilation remain pending; preview downscaling is deferred.

Beta 8 owner acceptance: correct calendar ellipsis truncation and custom title confirmed on device. Flash 1707823/1835008 B (93.1%, 127185 B margin), static DRAM 62092/180736 B (34.4%). Compared with beta 2, +3360 B flash and +72 B static DRAM. No new runtime heap snapshot or detailed host test output supplied.

## 0.5.0 beta 9 — Sensor symbols

Add optional sensor icon IDs 1–12; none/absent retains existing layout. Original monochrome 16x16 bitmap row masks occupy 384 bytes of raw icon data and render as 64x64 shapes in the existing weather text bands. New ICON kind uses the existing progress field as a validated icon ID, and set_icon_widget advertises support; older firmware receives a normal sensor payload. Atomic scenes retain the same bounded schema. Numeric formatting, threshold accent color, heartbeat and stale handling are unchanged. Editor uses the identical masks and placement; native options use a bounded selector. No changes to gauge, graph, progress, status, weather, calendar or date layout. Host tests and firmware compilation remain pending.

Beta 9 owner feedback: sensor symbols work, but humidity and water are difficult to recognize; saving a scene resets the selected orb to the first one. No beta 9 build statistics or detailed host test output supplied.

## 0.5.0 beta 10 — Large value and symbol refinement

Add Large value as a separate entity-backed widget kind. It uses existing text storage, circle-fit geometry, threshold colors and the existing scene payload with progress -1; the dedicated action advertises support and older firmware receives a normal sensor. Fresh data hides the label and displays a larger accent-colored value plus optional muted unit. Stale data uses existing labeled stale rendering. Two existing 16x16 icon masks are replaced: humidity uses a drop and separate percent mark; water uses a larger filled drop with a highlight. Stable icon IDs remain unchanged. The designer mirrors the bitmap and text bands. Save/reload passes the selected orb to the same scene; switching scenes resets to orb 1. Host regression and build/physical validation pending.


## 0.5.0 beta 11 — Water symbol refinement

The owner accepted the beta 10 humidity symbol and requested the same drop for Water, without the percent mark. Copy the seven leftmost columns of the humidity mask and shift four cells right, preserving its exact silhouette and vertical position. Firmware and designer share the revised 16x16 mask; icon ID 11 and data size are unchanged. Add regression coverage for the exact translated shape. No other widget changes. Host, build and physical validation remain pending; large-value and selection-retention acceptance have not been separately reported.

Beta 11 owner accepted the revised Water droplet. No separate confirmation of large-value, selection retention, build memory or detailed host regression was supplied.

## 0.5.0 beta 12 — Designer validation

Preserve normalized slot schema and defaults. Shared normalization rejects malformed/overlength entity IDs and label/unit fields, invalid history periods/automatic scale types, and non-string status-rule fields. The designer selects the affected orb for local source validation and server errors prefixed with Orb N, and distinguishes successful save with failed reload from complete success. Add mixed weather/date/calendar/symbol/large scene roundtrip and malformed-input tests. Existing widget layouts, firmware and APIs are unchanged. Host regression and owner acceptance pending.

Beta 12 owner confirmed missing-source validation and navigation to the affected orb, but the error at the top was outside the viewport when saving lower on the page.

## 0.5.0 beta 13 — Save feedback visibility

Retain the top status and mirror scene-save feedback into a full-width status region immediately above the sticky save controls. Errors use the HA error color, a visible border, and an outline around the affected orb and its settings panel. Success also appears beside the save controls. Keep the feedback in editor state through renders; clear on draft edits, opening another scene or retrying. No firmware or schema changes. Added regression assertions for feedback text, visibility, selection and clearing; the owner installed beta 13 and confirmed correct browser feedback on 2026-12-11. The owner also confirmed the large-value display and selected-orb retention. Final host regression and firmware compilation are recorded below.

## 0.5.0 final release validation

Owner-reported final validation on 2026-12-11 at `9b141eb3363653fee96239ca1a39053c0b2f83da`: 78 Python tests, JavaScript syntax check, both JavaScript test programs and all nine C++ host test programs passed. Firmware compiled and was flashed successfully. Flash 1709251/1835008 B (93.1%, 125757 B reported margin before padding); static DRAM 62164/180736 B (34.4%). Runtime heap and extended validation were not measured.

The finalization commit updates documentation and example package references only. The runtime source and tests are identical to the validated revision. The previously deferred validation remains outstanding; no additional physical tests are claimed. The owner published [v0.5.0](https://github.com/LeDomme/OrbDeck/releases/tag/v0.5.0) on 2026-12-11, targeting `dbce388a86cc60dc5a85f32114237bbc378a7900`.

## 0.6.0 beta 2 — Spanning progress

Append SPAN_PROGRESS to the firmware enum and validate a nonnegative progress argument. The new action advertises support without changing required actions or existing scene payloads. HA derives segment percentage as clamp(total*5-(slot-1)*100,0,100), using the existing bounded numeric normalization. Center shows total percent, outer payloads change only with their segment or style. The 220x40 bar fits inside the 112px ring; no additional framebuffer or persistent firmware state. The browser uses matching integer geometry. Validate firmware fit and runtime heap on device, all five segments, stale handling, normal scene switching, and rotation. Owner confirmed all nine practical acceptance checks on 2026-12-13, including synchronized settings, 0/20/50/72/100% rendering, preview/device parity, threshold colors, save/export/import, scene switching, rotation and unavailable entity handling. Firmware compiled and was exercised successfully: flash 1709883/1835008 B (93.2%, 125125 B reported headroom), static DRAM 62204/180736 B (34.4%). Compared with v0.5.0, +632 B flash and +40 B static DRAM. Detailed host regression output and runtime heap measurements were not supplied.

## 0.6.0 beta 3 — Multi-Orb Text and Value

Add pure five-glyph formatting helpers and mirror them in the designer. One shared configuration is validated in native/editor/import save paths. Existing Large value and blank actions carry the characters with the existing atomic scene transport; no new firmware kind, action, storage or artwork. The visible progress name changes only; stored IDs remain stable. Test mixed scene roundtrip, name retention, centered/right-aligned glyphs, overflow, threshold colors, missing sources and dispatch/rotation. JavaScript syntax and formatter smoke checks passed in isolation; full regression and owner acceptance pending.

## 0.6.0 beta 4 — Multi-Orb Text marquee

The owner marked all twelve beta 3 acceptance checks complete and requested marquee for longer text. Beta 4 reuses graph sample storage for up to 32 decoded text glyphs, uses an unsigned monotonic phase and existing render cadence, and adds capability discovery. Heartbeats renew TTL without resetting the unchanged message. The render snapshot changes only visible glyph/kind, avoiding redundant redraws. Test wrap, TTL, invalid bounds, new text reset, firmware fallback, import/export and live preview. Full automated regression, firmware compilation, static/heap measurements and physical acceptance pending.

Owner-reported host regression on 2026-12-13 at `682ee0182a07c3ae88b0e9cf40b516b83ddab443`: all 86 Python tests, JavaScript syntax and both JavaScript test programs passed. Eight C++ test programs passed; widget_state_test.cpp did not compile due to duplicate local variable name `rev` in the new marquee test. Rename the new variable to `marquee_rev`; no firmware or companion runtime changes. Repeat the full regression before publishing beta 4. Firmware compilation and physical acceptance remain pending.

Owner confirmed beta 4 functionality on 2026-12-13, including long-text export/import after refreshing the cached browser frontend. The initial five-character input limit was resolved by refreshing the frontend; no additional code change was required. The initial host run passed 86 Python tests, JavaScript syntax and both JavaScript test programs, and eight C++ programs; the ninth had a duplicate local variable name corrected in `5861f541778920e2031b4d5e6528019a3e761d2e`. Final host rerun output, firmware build size and runtime heap measurements have not been supplied.

## 0.6.0 beta 5 — Multi-Orb Graph

A coordinated graph reuses existing bounded history and firmware sample arrays. Interpolation produces 31 points with five segments of seven points, sharing four endpoints. The center displays the current value and unit while outer payloads retain fixed text so unchanged segments do not redraw merely because the live value changes. The new firmware graph kind is appended, with an optional capability action and atomic scene support. Verify one Recorder query, shared scale and endpoint continuity, fallback, browser/firmware geometry, all existing tests, device flash fit and runtime heap. JavaScript syntax and segment smoke checks passed in isolation; full regression and owner acceptance pending.

Owner confirmed all eleven practical checklist items on 2026-12-13: widget selection, five-panel Recorder curve, adjacent segment continuity, automatic and fixed scaling, center value/unit, threshold colors, preview/device parity, save/export/import, scene rotation and regression checks of independent graphs and marquee. Detailed final host regression, firmware build size and runtime heap measurements have not been supplied; no-history/unavailable handling and alternate-firmware fallback were not separately confirmed.

## 0.6.0 beta 6 — Unified Notification System

Owner approved replacing the temporary widget/text beta actions with one native HA service set; no notification editor or compatibility aliases. The HA queue validates IDs, content, durations and RGB, resolves stable scene IDs and uses monotonic deadlines with a scheduled expiry callback and a 15-second heartbeat. Separate rendering context retains its own graph cache; firmware notification bank has the same bounded slot layout and existing atomic validation, with a token and 30-second maximum lease. Test host queue semantics, dispatcher selection/rotation isolation, lease rollover and token suppression, malformed inputs, live scene selection and template actions in actual HA. Verify runtime heap and flash on device; the extra volatile bank consumes additional RAM. Full regression and pinned firmware compile pending.

Owner-reported host regression on 2026-12-14 at `a3f706b0fbfff99c918014535e2766bb24434387`: all 94 Python tests, JavaScript syntax and both JavaScript test programs passed. Eight C++ test programs passed; widget_state_test.cpp retained a call to the removed SceneState::notify method. Replace it with set_notification using a valid presentation token and preserve the original expiry/return assertions. No runtime source changes. Repeat the host regression before publishing beta 6; pinned ESPHome build and native HA action UI validation remain pending.

Owner-reported ESPHome 2026.11.3 / ESP-IDF 5.5.6 remote build on 2026-12-14 at `6813d3bf2a5f72b1581b50f98cfba7637b25c82d` failed before flashing: `esphome::StringRef` has no `data()` member. Use validated indexed token access for validation, comparison and copying instead. Add a non-null-terminated bounded TokenView regression without data(), iterators or implicit string conversion. Firmware-only correction; companion protocol and version unchanged. The existing beta 6 release is not retagged. Repeat the ESPHome build and host regression; hardware acceptance remains pending.

Owner confirmed successful firmware compilation/installation and companion update with the StringRef correction on 2026-12-14, and reported all practical notification tests completed successfully on 2026-12-15. The final host regression output, flash/static RAM figures and runtime heap measurements have not been supplied.

Owner reported two non-blocking automation editor presentation issues: after saving, the Widget scene selector displays the raw scene ID instead of the selected scene title; the Message field description lacks a note about HA template support. Address both alongside the next scoped beta, not in a separate release. Preserve stable scene IDs in automation data and verify the saved/reopened selector resolves the title, including scene renames. Verify the Message field explains HA templates (YAML mode). Root cause of the selector presentation issue is not yet verified.

## 0.6.0 beta 7 — Single-orb Text widget

Use one Text kind with static label or entity source, no unit/thresholds. Reuse the 32-byte sample buffer for decoded glyphs (no extra per-slot state) in both normal and notification banks. Whitespace is collapsed and dynamic text beyond 32 glyphs ends with an ellipsis. The bounded integer layout tries scales from 26 down and at most four lines, tests each line rectangle against radius 105, preserves words of up to ten glyphs, permits splitting longer words, and chooses the first largest fitting scale. Matching JS preview uses the same offsets and geometry. Atomic transport carries text in widget_values with zero graph counts; older firmware receives a shortened Large or Sensor payload. Standard HA scene dropdown replaces custom-value mode (stable scene IDs remain); Message help now mentions Jinja2 templates in YAML mode. Validate title display in saved automations, scene renames, text layouts, rotation and notification paths. Isolated JS syntax, wrapping, circle bounds, text raster and unavailable-source checks passed; full host regression and ESPHome compile pending. No new measured flash/RAM values.

Owner confirmed successful operation and marked all 14 practical checklist items complete on 2026-12-15, including static/dynamic text, wrapping, color, preview, unavailable state, scene export/import, rotation, scene notifications and both notification UI corrections. Owner-reported firmware build: static DRAM 62772/180736 bytes (34.7%), flash 1715003/1835008 bytes (93.5%, 120005 bytes reported application partition headroom). Detailed final host regression output, runtime heap and scene-rename behavior were not separately supplied.

Owner requested a clearer widget-type ordering in the next beta, not a separate release. Group independent widgets logically, keep Disabled easy to find, and keep Multi-Orb types together at the end; consider category headings in the designer and a matching order in the native options form. Preserve all stored kind identifiers, existing scene files, and firmware enum values. Verify selection, save/reopen and import/export after the change.

## 0.6.0 beta 8 — Reusable API data sources

Owner approved central Data Sources editor and native HA sensors, plus the grouped widget selector. Implemented bounded source configuration, JSON field paths, shared periodic polling, explicit response test, admin-only source CRUD, write-only HTTPS headers, public-only DNS-pinned transport without redirects/proxy, stable sensor IDs and private atomic storage. Native sensor platform is shared across the integration and loaded once; verify actual HA setup/registration, persistence, updates and removal. No firmware source changes; retain beta 7 firmware. Host tests use dependency-free fake HA/HTTP modules for config/path/type/address validation, credential handling, shared polling, failure/recovery, stale result suppression, save/restart/delete and resolver validation. JavaScript syntax and grouping checks passed in isolation; full Python/JS suite, live HTTP endpoints and HA UI not run here. Verify 16-source/field limits, timeouts/body limit, actual DNS restriction, no header exposure, Recorder and integration restarts before advancing.

On 2026-12-15 the owner reported successful practical operation of beta 8, including the new Data Sources view, sensor creation and grouped widget selector. The supplied Open-Meteo screenshot shows two registered sensors with numeric values and an OK update status. API failure/recovery and HTTP header handling were explicitly not tested by the owner; keep these open for the next validation gate. Detailed final host regression output was not supplied. No firmware changes.

## Proposed follow-up: editor consistency and shared rotation library

Owner requested a consistent editor design using the existing Scenes view as the reference for usability and appearance. Proposed Beta 9: extract/reuse shared panel, selection, heading, form, action and save-feedback patterns; align Scenes, Rotation and Data Sources without changing the proven scene workflow. Rework Data Sources into a library selection/header with New, Duplicate (without copying credentials), Delete, consistent form sections for connection and sensor fields, test/preview feedback and a shared Save/Reload-discard action area. Preserve existing source/field IDs and credentials, unsaved draft safeguards, validation, sensor registrations, and source storage. Align the existing Rotation view visually, without implementing a second temporary rotation model. Verify desktop/narrow layouts, keyboard use, error visibility, save/discard, and all existing functions. Repeat outstanding API error/recovery and header tests with non-secret test credentials. No firmware changes anticipated.

Proposed Beta 10: shared named rotation library, analogous to the shared scene library. Each complete five-display OrbDeck device selects one reusable rotation by stable ID through a native HA select entity (usable from the device page and automations); each device retains its own rotation enable switch, timing, position and runtime state. One named rotation can be assigned to multiple devices; no separate playlists per physical display. Support create, duplicate, rename, edit and delete with clear usage information and explicit save/revision checks. Migrate legacy per-device playlists with stable scene references and ordered durations; reuse exactly matching playlists, preserve each device assignment and persisted enabled preference, retain legacy data until migration is verified, and handle empty/invalid playlists safely. Renaming does not change assignments. Block deletion of assigned rotations until reassigned or explicitly unassigned; edits that change an effective running playlist stop affected rotations using existing policy, without affecting other devices. Preserve scene deletion safety, notification precedence, firmware handoff/expiry and independent rotation control. Verify restart, migration, multiple devices sharing or choosing different rotations, assignment changes, deletion guards and automation selection before proceeding. No firmware changes anticipated.

## 0.6.0 beta 9 — Consistent editor design

Shared Scenes-style panel and save feedback helpers now serve all three views. Data Sources uses independent library/connection/sensor/test cards, collapsed saved fields and advanced headers; copy creates an unsaved credential-free draft with unique name and fresh field IDs. Rotation retains existing per-device data and control, separated visually into selection and playlist panels. Added `node tests/test_frontend_editor.cjs` with minimal DOM doubles to check source/rotation interactions, error feedback, discard guards, duplication and save payloads. The same test logic and JS syntax passed in isolation before committing; full Python and existing JS regression, actual HA browser appearance, keyboard navigation, API failure/recovery and HTTP headers remain to be verified. No firmware changes or new memory measurements needed. Shared named rotation library remains beta 10.

On 2026-12-15 the owner confirmed beta 9 functionality and checked all 14 practical acceptance items, including API failure, recovery after correcting the endpoint, HTTP headers/authentication and existing scene/rotation operation. Automatic recovery on an unchanged endpoint and full host regression output were not separately verified.

## 0.6.0 beta 10 — Shared rotation library

Migrate legacy per-entry playlists into named shared definitions in the existing catalog with stable IDs and assignment markers (including null for unassigned), keeping original entry options. Exact ordered matches share a definition; runtime and persistent enable intent remain per-entry. Serialize definitions/assignments/scene deletion under the existing lock with optimistic rotation revision including scene data. Native select changes assignments by ID; UI uses same commands, immediate assignment separate from drafts. Effective playlist changes stop affected loaded devices and disable unloaded entries; clear reachable running overrides; notifications unchanged. New tests cover migration, assignment/deletion/revision and scene deletion; existing dispatcher regression now checks clear override. JS syntax and simulated editor tests passed. Python tests not executed here; real HA setup/migration/restart and multiple devices pending. No firmware changes.

On 2026-12-15 the owner confirmed beta 10 functionality and completed all 17 practical checklist items, including migration, rotation selection, restart persistence and notifications. Actual multi-device operation and detailed final host regression output remain unverified.

## 0.6.0 beta 11 — Analog clock and designer cleanup

Beta 11 adds **Analog** to the native ESPHome Clock Face select. The center orb displays a procedural analog dial with white hour/minute hands, turquoise seconds hand, 60 tick marks and cardinal numerals; the four outer orbs retain the digital hour/minute digits. The center updates once per second while unchanged outer digits are not redrawn. In 12-hour mode the dial includes AM/PM and the outer leading zero is blank. Before time synchronization, the dial displays NO TIME without hands and the outer digits show dashes. Existing brightness and night limits apply; Clock Colon has no effect on Analog. Select Analog directly or use the existing set_scene_override API with `face_name: Analog`. Base-clock rotation steps and notification precedence are unchanged. The new stable render ID is appended; previous faces and legacy preference mappings are unchanged. No new image assets or framebuffer. Firmware build, memory usage and physical appearance remain to be verified.

The sidebar panel and its header are now **OrbDeck Designer** (the existing URL and integration/device names are unchanged). The Rotation view manages reusable playlists only. Device assignment controls were removed from the designer; the read-only assignment summary and deletion guard remain. On the HA companion device page, choose a rotation using **Rotation** and start/stop it using **Scene rotation**. Selection alone does not activate playback. Reassign or select No rotation before deleting a playlist; a disabled assigned integration entry must first be enabled to change its assignment. Existing IDs, saved assignments and switch behavior are unchanged. The obsolete designer-only assignment WebSocket command is removed.

Isolated C++ geometry/time regression compiled and passed using the fetched new header/test copied into the local test environment; all 86,400 second values and angle symmetry/ranges checked. Simulated JavaScript editor interactions and syntax passed. Complete repository checkout unavailable to the local compiler (GitHub DNS failure); full host regression, ESPHome compile, physical validation and memory measurements remain pending. No new measured memory figures.

On 2026-12-15 the owner reported a successful firmware build and acceptable appearance of the hybrid Analog face. Owner-reported application flash: 1716447/1835008 bytes (93.5%, 118561 bytes reported headroom); static DRAM: 62772/180736 bytes (34.7%). Compared with beta 7, +1444 bytes flash and unchanged static DRAM. The owner clarified that the original intent was an independent single-orb analog clock widget, optionally displaying other time zones alongside sensor widgets, and requested configurable color. No separate confirmation of the remaining beta 11 checklist, runtime heap or detailed host test output was supplied.

Proposed beta 12 — Independent analog clock widget and color controls. Keep the existing hybrid Analog base face and add an independent Analog Clock widget to any single orb, including multiple clocks in one mixed scene. Provide per-widget IANA time-zone selection (default HA local zone), optional short location label, configurable dial/hand accent and optional seconds hand. Evaluate a bounded zone-offset delivery from HA with zoneinfo and periodic DST-aware refresh, while firmware derives each clock locally from synchronized time without per-second HA calls; define stale/unavailable behavior, including timezone transition and reconnect. Reuse procedural dial geometry, avoid new artwork/framebuffers, preserve scene IDs, add matching preview, rotation/notification support and export/import. Give the existing hybrid face an independent persistent Analog Color control consistent with the Digital/Digital Glow controls; retain its existing white/turquoise default palette. Final field choices and implementation pending owner approval. Verify time zones including fractional-hour offsets, DST, local date rollover, time synchronization, color/brightness, mixed widgets, dirty redraw, scene compatibility and memory. Additional calendar evaluation follows.

## 0.6.0 beta 12 — Independent analog clock widgets

Owner approved removal of the hybrid base face and deferred the remaining beta 11 checklist to beta 12. Reuse procedural geometry as a new independent analog widget kind. Existing styled value encodes bounded signed UTC offset seconds, progress is a validated 0/1 seconds flag, and label uses '-' for absence. ClockFrame captures synchronized UTC seconds-of-day only for widget layers; calculate local time using modular arithmetic and quantize to minutes when seconds are hidden. Dirty detection compares only analog slot times in addition to normal widget revisions. HA zoneinfo resolves local/IANA zones with DST on the normal heartbeat; stale after TTL and unsynchronized shows NO TIME. No additional per-slot storage. Both scene banks use atomic existing transport. Legacy scene files without clock fields are accepted for non-analog slots; new forms carry both fields. Retire face ID 11 with Nixie fallback. JavaScript isolated time-zone and raster tests passed; added C++ and Python regressions, but full host and ESPHome builds remain unexecuted here because the local checkout cannot resolve github.com. No new memory measurements.

On 2026-12-15 the owner confirmed all 15 beta 12 practical checklist items, including independent mixed-scene clocks, time zones, color/label, seconds-hand toggle, preview, brightness/night mode, rotation, notifications, scene export/import, existing base faces and beta 11 designer cleanup. Owner-reported application flash: 1717343/1835008 bytes (93.6%, 117665 bytes headroom); static DRAM: 62812/180736 bytes (34.8%). Compared with beta 11, +896 bytes flash and +40 bytes DRAM. Detailed host regression logs, runtime heap and extended DST/reconnect/multi-device tests were not separately supplied.

Owner feedback for next beta: reduce the optional analog-clock location label by one pixel-font scale step in both firmware and preview, retaining dial numerals and hand geometry. Add a native companion-device Activate scene button to explicitly display the already selected Widget scene without toggling the selector; reuse the existing explicit scene activation semantics (stop rotation, refresh the selected scene, indefinite Widgets override, preserve higher-priority notifications). Preserve direct activation when selecting a different scene. Test reactivation after Return to clock, while rotation is running, notification precedence, unavailable device behavior and native button.press automation. Bundle these refinements into the next approved feature step; no separate beta needed.

## 0.6.0 beta 13 — Calendar views and scene activation

Owner approved Countdown, Agenda, Event count and Month overview plus smaller analog label and Activate scene. Added bounded shared calendar event cache and pure time/calendar formatting, procedural month/agenda widgets and preview, native form options and previous scene-file import compatibility. Multi-Orb Calendar, month event markers and merged calendars remain deferred. Isolated JavaScript syntax, December month highlight, ISO year-boundary week and agenda raster checks passed. Added Python tests for period overlap/empty/error, leap-year/ISO week, DST countdown, shared cache, editor roundtrip and dispatcher activation/transport; extended JS and C++ tests. Full host regression, actual HA calendar service behavior, ESPHome validation/compilation, memory and hardware acceptance not run here. Verify calendar edits after cache interval, all-day and overlap, empty vs unavailable, six-row months, older scene imports, mixed scenes, notification/rotation and explicit activation before advancing.

Owner build on 2026-12-15: application flash 1719671/1835008 bytes (93.7%, 115337 bytes headroom), static DRAM 62884/180736 bytes (34.8%); +2328 flash and +72 DRAM versus beta 12. Firmware compiled and flashed successfully. Initial host run: 121 Python tests, one error in the pre-beta-12 import fixture because it removed only clock fields while retaining newly added calendar fields. Corrected the fixture to recreate the actual historical schema, extended beta-12 analog import coverage and retained strict rejection of impossible hybrid schemas. No runtime or firmware changes in this correction. Owner regression rerun on 2026-12-15 at 0ae54841941e247a4a9accaa0eb7c2798721f0c1: 121/121 Python tests passed, JavaScript syntax and all three frontend test scripts passed, all ten C++ test programs compiled and passed. The compiler reported a non-blocking range-loop string copy warning in widget_layout_test.cpp; address during final stabilization. Pre-release v0.6.0-beta.13 created successfully. Firmware already built and flashed at 65b43d4; the intervening correction changed only tests and documentation. Practical HA/display acceptance and runtime heap measurements remain pending.

On 2026-12-15 the owner reported that all other beta 13 functions work, including the new Activate scene button; the month preview screenshot showed adjacent two-digit dates touching. Owner accepts the existing device control order; no change requested. This is overall practical feedback, not separately logged verification of every edge case.

## 0.6.0 beta 14 — Month grid readability

Beta 14 is a focused month readability correction: use solid procedural 3x5 digit glyphs, scaled to 6x15 pixels per digit with a two-pixel intra-number gap. Two-digit dates occupy 14 pixels on the existing 22-pixel column pitch, leaving eight pixels between dates; 15-pixel glyph height leaves five pixels between rows. Highlight shrinks to 18x17, preserving the round safe area. Firmware and designer share matching glyph tables and geometry. No changes to calendar data, device controls, stored scenes or widget buffers. Correct a non-blocking string-copy warning in the host layout test. Isolated JS syntax, raster highlight, glyph table and all 217 grid positions passed; added C++ bounds/spacing and JS source-parity assertions. Full host rerun, firmware compilation, memory and physical readability still pending.

On 2026-12-15 the owner accepted the revised month readability for now. This completes the requested visual refinement and overall feature feedback for beta 13/14. A separate beta 14 full host regression log, build measurements and runtime heap snapshot have not been supplied. The beta 14 GitHub pre-release exists. Final stabilization is the next proposed gate; optional calendar extensions remain deferred.

Owner supplied the beta 14 build report on 2026-12-15: application flash 1719791/1835008 bytes (93.7%, 115217 bytes headroom); static DRAM 62884/180736 bytes (34.8%). Compared with beta 13, +120 flash and unchanged static DRAM. Compared with v0.5.0, +10540 flash and +720 static DRAM. Owner reports the firmware was flashed. Full beta 14 regression output and runtime heap remain unverified.

## Stable firmware channel maintenance

The stable branch must point exactly at a published, non-prerelease OrbDeck release commit. Do not merge development branches directly into it. Only move it after successful release-candidate validation, hardware acceptance, matching companion metadata and explicit owner approval. Keep the published release tags immutable. A normal release must advance the channel to the approved tag using a fast-forward update; never use force pushes or silently roll back the channel. If a release has a defect, document it and publish an approved corrective release. Keep exact references available for individual recovery. Source refresh does not trigger automated OTA installations.

## Historical user-documentation snapshots

The former user guides mixed historical beta descriptions with installation and usage. They are preserved in Git history: [README before the user-guide rewrite](https://github.com/LeDomme/OrbDeck/blob/a61a40b99ac0234b8650e17f33eac70efcaf023b/README.md), [former companion guide](https://github.com/LeDomme/OrbDeck/blob/a61a40b99ac0234b8650e17f33eac70efcaf023b/docs/home-assistant.md), and [former Device Builder guide](https://github.com/LeDomme/OrbDeck/blob/a61a40b99ac0234b8650e17f33eac70efcaf023b/docs/device-builder.md). These are historical references, not current installation instructions. Detailed implementation notes, test evidence, old beta API behavior and release history remain in this guide, architecture, roadmap and changelog.


## Adding or maintaining translations

Use explicit English source keys with `this.tr("...")` for Designer UI labels and `this.tr("... {name}", {name: value})` for interpolated messages. Never translate entity IDs, option IDs, names supplied by a user, stored configuration, or arbitrary data. Keep all seven `frontend/locales/*.json` catalogs in sync, with identical placeholder names; use count-neutral phrasing when a count is embedded. English source keys are also the fallback. Native Home Assistant configuration and entity/action translations are separate: update `strings.json` and all seven `translations/*.json` files together. Keep English native translations identical to strings.json. Run `tests/test_ha_translations.py` and `tests/test_frontend_i18n.cjs` as part of the usual host suite and manually review narrow and wide layouts in HA. Date labels on the physical display must fit existing glyph/field limits. Do not add a firmware dictionary or change stored values for translation.
