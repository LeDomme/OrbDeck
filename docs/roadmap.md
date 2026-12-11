# OrbDeck roadmap

Current baseline: [0.4.0 stable](https://github.com/LeDomme/OrbDeck/releases/tag/v0.4.0), published by the owner after successful final host regression and beta 21 hardware acceptance. The reduced release gate is complete; deferred checks are not claimed passed. The 0.5.0 widget-extension release gate has passed its technical checks; publication is pending owner approval. The ordered plan below remains the project's source of truth.

## Development rules

- Work through the current milestone in the order listed. Do not start a later milestone or add unrelated features unless the project owner explicitly agrees to change the roadmap.
- Finish and test one focused change before moving to the next. Fix blocking regressions before adding features. Update this roadmap when scope or acceptance status changes.
- Distinguish implemented features, automated tests, and physical validation. Close issues when their scoped work is complete; carry any remaining acceptance checks explicitly into the roadmap or an open issue.
- Preserve the original hardware, 4 MB flash, existing OTA layout, local-first operation, and stable device/scene identities. No PSRAM requirement, mandatory cloud or automatic recurring builds. Keep new clock artwork out of the current scope.
- For firmware changes, check actual application partition usage and runtime heap on hardware. Do not equate successful linking with a successful partition check. Release only after the relevant tests and owner approval.

## Completed milestone: 0.4.0 — Complete clock controls and stabilize

### Delivered through beta 21

- Original five-display ESP32 hardware, shared reset, native ESPHome/ESP-IDF, physical buttons, encrypted API, authenticated OTA and diagnostic entities. Initial bring-up and OTA confirmed on one unit.
- Standalone clock with SNTP/HA time synchronization, timezone, 12/24-hour display, brightness and persistent selection. Native clock choices: Digital, Nixie HD, Nixie, Digital Glow, VFD and Retro LED; Test Pattern is a separate diagnostic. The owner confirmed the beta 15 menu cleanup and beta 16 Retro LED appearance. Original upstream JPEGs and VFD Matrix remain removed. Beta 17/19 build memory and beta 17/18 runtime heap figures are documented below; full preference migration/reboot checks for all retained faces remain outstanding.
- Five independent sensor, gauge, progress, status and graph widgets; dynamic colors, unavailable/stale states and Recorder history. Print, server, energy and room-climate layouts can use these generic widgets.
- Shared HA scene catalog, visual editor with firmware-matched preview, create/edit/delete, per-device selection and rotation. Creation, persistence across HA restart, graph preview, scene deletion, glitch-free rotation and enabled-state restoration confirmed on one installation. Legacy shared-catalog migration and multi-device operation remain unverified.
- One temporary face/widget override and one higher-priority text notification, with cancellation, monotonic expiry and return to base. Host tests cover overlap and expiry; broader physical disconnect tests remain outstanding.
- Device Builder package, automatic local artwork generation, manual CI, install/migration/recovery documentation. Build/reflash and OTA confirmed on an existing board; genuinely blank-device installation remains unverified.

### Ordered remaining work

1. **Beta 17 — Automatic night mode (completed; owner acceptance).** Configurable enable, schedule and night brightness. Preserve the normal brightness setting; define behavior for midnight crossing, unsynchronized time, manual changes and restart. Keep operation local after time sync; expose equivalent HA controls. Software dimming only, not physical backlight control. Host schedule/brightness tests passed. Initial hardware checks confirmed native controls, dimming, return to normal brightness and dimmed widgets/notifications. Night brightness initially reverted after restart; the owner subsequently confirmed persistence after the requested retest with the existing flush interval. Default increased to 30% based on hardware feedback. Initial runtime snapshot: free internal heap 105112 B, minimum 91592 B, largest block 90112 B, full redraw 305 ms at 125 s uptime. The tester confirmed operation with OrbDeck Wi-Fi blocked. Beta 17 build summary: flash 1760391/1835008 B (95.9%; 74617 B headroom), static DRAM 59804/180736 B (33.1%). The owner agreed to retain the 60-second preference flush interval. Night mode feature acceptance is complete; proceed to configurable buttons. Monitor actual partition fit for each subsequent firmware change; the build summary excludes possible binary padding.
2. **Beta 18 — Configurable buttons (functional acceptance complete).** Six persistent native selects, 800 ms long-press threshold, one action on release, existing defaults retained, local dispatcher and equivalent remote API action. Pure host gesture/action mapping test passed. The owner confirmed all nine user-facing acceptance checklist items, including defaults, six bindings, no double execution, remote execution, persistence and offline control. Runtime snapshot at 34 s uptime: free internal heap 105480 B, minimum 94292 B, largest block 102400 B, full redraw 308 ms, Wi-Fi -70 dBm. Firmware runs on hardware; exact beta 18 build size was not captured. The owner deferred measurement to beta 19, which is now recorded below. Detailed regression and long-term stability remain part of stabilization.
3. **Beta 19 — Clock color settings (completed; owner acceptance).** Independent native RGB controls for Digital and Digital Glow; off restores exact original palettes. Persist custom settings, retain global/night brightness and leave artwork and other scene layers unchanged. Pure palette tests passed. The owner completed all ten feature checklist items, including both native RGB controls, original palettes, independent persistence, brightness/night mode, unaffected faces/widgets and offline operation. Build summary: flash 1775239/1835008 B (96.7%, 59769 B reported headroom before possible padding); static DRAM 60660/180736 B (33.6%). Combined increase from beta 17 is 14848 B flash and 856 B static DRAM; beta 18's separate contribution is unknown. No new runtime heap snapshot was supplied. Keep monitoring flash on each build; extended stability and edge-case regression remain in stabilization.
4. **Beta 20 — Configurable colon (completed; owner acceptance).** Persistent global Blinking, Steady and Off modes; preserve the existing blinking default. Off hides inactive dots while retaining supported AM/PM. All clock faces supported; test pattern and transient layers unchanged. Pure host colon-mode tests passed for all seconds, invalid time and unknown indices. The owner confirmed all ten feature checklist items, including all six clock faces, the three colon modes, supported AM/PM, unaffected widgets/notifications, persistence and offline operation. Build summary: flash 1775571/1835008 B (96.8%, 59437 B reported headroom before possible padding); static DRAM 60716/180736 B (33.6%). Compared with beta 19, +332 B flash and +56 B static DRAM. No beta 20 runtime heap snapshot was supplied. Feature acceptance is complete; comprehensive stabilization remains next.
5. **Beta 21 — Display diagnostics cleanup (completed; owner acceptance).** Move Test Pattern out of the base clock menu and preserve its render ID and legacy override API. Add a 30-second native diagnostic button. Existing saved clock IDs stay compatible; a saved test pattern falls back to Nixie. Owner confirmed all five smoke-test items (retained clock, menu cleanup, diagnostic button, 30-second return, build memory). Flash 1775839/1835008 B (96.8%, 59169 B reported margin before padding), static DRAM 60740/180736 B (33.6%). No new runtime heap snapshot supplied.
6. **Reduced stabilization and release gate (owner approved).** Reuse prior feature-by-feature physical acceptance rather than repeat the full matrix. Before stable release:
   - [x] Complete host regression on release commit `8734fc311920053013015f58cd79a6703d40c5d9`: 58 Python tests, both JavaScript test scripts and all nine C++ test programs passed (owner terminal output).
   - [x] Final ESPHome build and static memory report supplied by owner; firmware installed and beta 21 smoke test accepted. Release metadata changes do not modify firmware source.
   - [x] Finalize README, release version and changelog.
   - [x] Owner published v0.4.0 after successful final regression.
   - Deferred to later milestones (not claimed passed): extended endurance/heap monitoring, exhaustive outage/reconnect and overlap regression, blank-device installation and USB recovery rehearsal, independent multi-device operation and controlled legacy companion migration. Keep the existing related issues open where verification remains outstanding.

Related open issues: [#2](https://github.com/LeDomme/OrbDeck/issues/2) controls/connectivity/recovery, [#6](https://github.com/LeDomme/OrbDeck/issues/6) notification acceptance, [#7](https://github.com/LeDomme/OrbDeck/issues/7) configuration/release validation.

## 0.5.0 — Widget extensions

Before new widget work, the owner approved a flash-budget investigation. Stable firmware has 59169 reported bytes of app-partition headroom (before padding).

0. **Beta 1 — Lossless artwork compression (build installed).** Improve build-time LZ4 match search and try lazy parsing, retain the smaller block per tile, preserve original PNGs, palette, 160x160 resolution, decoder and OTA layout. Owner installed firmware and reported 1769007/1835008 B flash (96.4%, 66001 B headroom), 60740/180736 B static DRAM (33.6%): 6832 B flash saved, unchanged static RAM. Separate complete-artwork comparison and physical appearance confirmation were not supplied. Continue lossless optimization before weather.
0a. **Beta 2 — Larger lossless artwork blocks (owner accepted).** Decode 24 output lines per block instead of 12, retain the original 12-line SPI transfers and exact source pixels. Offline comparison on the 24 VFD/Retro LED source PNGs measured 28443 fewer packed bytes than beta 1; complete comparison: stable 921596 B, beta 1 914765 B, beta 2 850163 B (64602 B saved versus beta 1). Owner installed and accepted appearance; flash 1704463/1835008 B (92.9%, 130545 B margin), static DRAM 62020/180736 B (34.3%, +1280 B). No new runtime heap snapshot. Stop compression work unless needed.
1. Weather widget: **beta 3/4 current weather (owner reported working and accepted spacing)** — weather entity, current temperature/unit, condition symbols, native and visual editor, legacy firmware sensor fallback. Beta 4 moves the unit band down six logical pixels in both firmware and preview based on owner feedback. **Beta 5 daily forecast (owner reported working):** per-orb Current/Today/Tomorrow/Day after tomorrow, local HA calendar dates, daily condition and temperature, bounded shared cache, editor preview and native configuration. No firmware changes. Owner confirmed functionality; detailed host regression and individual rotation/failure checks were not reported. No direct weather provider on ESP32.
2. **Beta 6 — Date/day-of-week widget (owner confirmed working).** Entity-free HA-local date, explicit timezone, German/English weekday selection, existing sensor renderer and matching designer preview. No firmware changes. Initial 68 Python tests passed; the frontend color-case assertion was corrected, and the owner subsequently confirmed functionality. Detailed rerun output not supplied. **Beta 7 — Calendar widget (owner confirmed display; title refinement requested):** single current/next event from HA calendar state, bounded title or fixed privacy label, HA-local start time/date, all-day support, no data fallback and matching preview. No separate calendar query or firmware changes. Multiple overlapping events and a full agenda are outside this first implementation. **Beta 8 — Calendar title refinement (owner accepted):** preserve titles up to ten glyphs, otherwise nine glyphs plus a single ellipsis, optional custom title, older firmware fallback to three periods, synchronized firmware and designer font. Owner reported small preview text looks acceptable when zoomed and on the display; overview downscaling refinement deferred. Owner confirmed correct truncation and custom titles on the device. Build: flash 1707823/1835008 B (93.1%, 127185 B reported margin), static DRAM 62092/180736 B (34.4%). Detailed host rerun and runtime heap not supplied.
3. **Beta 9 — Optional sensor symbols (owner confirmed functionality; two symbols need refinement).** Twelve stable monochrome 16x16 symbols, optional per-sensor setting, threshold/accent colors, compact symbol layout using existing weather text bands, matching preview and legacy fallback. Existing scenes are unchanged by default. **Beta 10 — Large-value display and symbol refinement (owner accepted).** Add minimal value/unit layout with threshold-colored value, no title or icon in fresh data, legacy sensor fallback, revised humidity and water masks, and preserve the selected orb when saving a scene. Owner requested the two symbol improvements and focus fix. Existing scenes stay unchanged. Owner accepted the revised humidity symbol; water needs further refinement. The owner confirmed the large-value layout and selection retention on 2026-12-11. Final host tests and compiled memory are recorded in the release gate below. **Beta 11 — Water symbol refinement (owner accepted).** Center the exact humidity droplet without its percent sign, preserve icon ID 11 and all other layouts. Owner confirmed the new Water appearance. Detailed beta 11 build and test output remain unreported; large-value and selection retention were subsequently accepted by the owner.
4. **Beta 12 — Designer usability and schema validation (owner confirmed error navigation; visibility refinement requested).** Select the offending orb on save errors; distinguish saved-but-reload-failed from complete success; tighten shared entity/text/history/status validation and test mixed new-widget roundtrips alongside existing widget types. Companion-only change. **Beta 13 — Save feedback visibility (owner accepted):** show errors and successful save feedback immediately above the sticky save controls, mark the affected orb and settings panel, keep feedback through renders and clear it on edits or opening a new draft. Owner reported beta 12 error navigation works but the top message requires scrolling. Owner installed beta 13 and confirmed correct feedback on 2026-12-11. Feature acceptance is complete; no stable release until final verification and owner approval.

### Final release gate (technical checks complete)

- [x] Feature-by-feature owner acceptance on one physical installation, including large-value display, selected-orb retention and beta 13 save feedback.
- [x] Prepare stable companion version metadata and draft release summary (not a published release).
- [x] Run all HA Python tests, JavaScript syntax/preview/color tests and every C++ host test on the release candidate.
- [x] Owner reported successful final firmware compilation and flashing, with application partition fit and static memory usage.
- [x] Record final results, update the Device Builder examples to the verified firmware revision and finalize README/changelog.
- [ ] Owner approval and publication of v0.5.0.

Owner-reported final validation on 2026-12-11 at `9b141eb3363653fee96239ca1a39053c0b2f83da`: 78 Python tests, JavaScript syntax check, both JavaScript test programs and all nine C++ host test programs passed. Firmware compiled and was flashed successfully. Flash 1709251/1835008 B (93.1%, 125757 B reported margin before padding); static DRAM 62164/180736 B (34.4%). Runtime heap and extended validation were not measured.

The release finalization changes documentation and example package references only; runtime firmware and companion code are unchanged from the tested revision.
- Previously deferred extended endurance, exhaustive outage/reconnect and overlap tests, blank-device installation/recovery, multi-device operation and legacy migration remain unverified. Do not mark these as passed.

Related issue: [#5](https://github.com/LeDomme/OrbDeck/issues/5).

## 0.6.0 — Advanced scenes and automation

1. Scene export/import with versioned format, validation, collision handling and recovery; never overwrite existing scenes silently.
2. Coordinated display-spanning content, subject to physical gaps and the existing serial SPI pipeline.
3. Richer notification presentation and automation controls; evaluate multiple identified overrides and explicit priorities only after defining expiry and cancellation semantics.
4. Evaluate a dedicated **Text / Large Text widget** (owner suggestion, 2026-12-11): display static text or the state of a Home Assistant text-capable entity in a single orb, without a numeric value, unit, icon or separate label. Explore reusing the Large value layout, circle-aware scaling, bounded multiline wrapping, truncation and configurable color, with matching designer preview. Keep scene text distinct from temporary prioritized notifications. Define payload limits, stale/unavailable behavior, legacy fallback and memory budget before implementation.
5. Review remaining optional features such as an analog clock and additional calendar content. No extra clock artwork unless separately approved.

Gate: backward-compatible scene storage, predictable priorities, safe imports, bounded memory and multi-device testing.

## 1.0.0 — Stable public release

- Complete and reproducible first installation, updates, rollback/recovery and migration documentation.
- Hardware acceptance across multiple original-compatible devices, extended stability tests and regression coverage.
- Review licensing/provenance, version compatibility and release artifacts. Evaluate public Marketplace catalog submission separately.
- No unresolved blocking defects; owner-approved release.

## Original milestones (historical)

The first roadmap used firmware milestone numbers; these are not direct equivalents of subsequent companion/shared release tags.

| Original milestone | Scope | Status at beta 16 |
|---|---|---|
| 0.0.1 | Repository, licenses, hardware sources, docs and manual CI | Implemented |
| 0.0.2 | Five-panel bring-up, reset, RAM/SPI tests | Initial physical bring-up verified; extended checks carried to 0.4.0 |
| 0.0.3 | Buttons, API, OTA, recovery | Core verified; remaining checks in #2 |
| 0.1.0 | Nixie/digital clock, SNTP, restore | Core implemented and exercised; full acceptance in 0.4.0 |
| 0.2.0 | Scene and widget engine | Implemented and exercised |
| 0.3.0 | HA sensor, gauge, weather, print, server and energy scenes | Generic widgets implemented; dedicated weather work in 0.5.0 |
| 0.4.0 | Temporary notifications, priorities, automatic return | Core implemented; remaining acceptance in #6 |
| 0.5.0 | Bounded runtime configuration/editor | Core editor delivered early; migration/release checks in #7 |
| 1.0.0 | Public release, installation and migration | Planned |

## Non-goals

New PCB, mandatory external services, LVGL without measured justification, arbitrary on-device scripting, automatic daily builds, and distribution of unverified third-party artwork. Preserve the original form factor and the standalone clock use case.
