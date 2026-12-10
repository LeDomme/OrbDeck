# Roadmap

All feature milestones are planned, not implemented unless explicitly marked.

| Version | Scope | Gate |
|---|---|---|
| 0.0.1 | Repo, licenses, hardware sources, docs, experimental test firmware and manual CI | Config/build validation |
| 0.0.2 | Five-panel bring-up, shared reset, RAM/SPI tests | Physical verification |
| 0.0.3 | Buttons, native API, authenticated OTA, recovery | Reliable offline/online operation |
| 0.1.0 | Original-style Nixie clock, digital clock, SNTP, remote clock selection, restore | Clock works independently after sync |
| 0.2.0 | Scene and widget engine, local and remote controls | Coordinated and individual displays |
| 0.3.0 | HA sensor, gauge, weather, print, server and energy scenes | Live HA data, unavailable/stale states |
| 0.4.0 | Temporary notifications, priorities, automatic return | Overlap, cancellation and timeout tests |
| 0.5.0 | Bounded runtime configuration/editor | Persistent schema, safe updates |
| 1.0.0 | Install docs, public release and migration guide | Hardware and software acceptance |

## Next companion milestones

The published companion v0.3.0 adds the visual scene editor and HA color wheel. The earlier table describes firmware milestones; companion release numbers do not imply completion of all firmware milestones with the same number.

The next development focus (v0.4.0) is to simplify installation before expanding functionality:

1. Device Builder core-package build and reflash on existing ESP32 confirmed. OTA via Device Builder confirmed on the existing ESP32. Verify a genuinely blank-device installation. Use Device Builder for future hardware testing and firmware updates.
2. Automatic build-time artwork implemented, all 24 generated PNGs committed, and Device Builder compilation and graphics on the physical device confirmed at revision `ad4232e`. OTA transport confirmed; record exact partition usage and verify all three faces individually. Original artwork was historically a pinned hash-verified build input; beta 13 removes it from the build. Verify per-device credentials for multiple units using the local device configuration rather than mandatory global API/OTA secrets.
3. Shared catalog implemented in 0.4.0 beta 1; new scene creation, saving, color wheel and persistence across HA restart confirmed. Verify migration from surviving legacy entries and independent multi-device operation. Move scene definitions to a shared HA-side persistent catalog independent of device entries. Migrate existing entries losslessly, including legacy slots, scene IDs and per-device rotation references; resolve name/ID collisions without silently dropping layouts. Preserve individual device selection and rotation settings. Do not remove old entries before migration and backup. Support creating scenes independently of a connected ESP.
4. Firmware-matched pixel preview implemented in 0.4.0 beta 3 and side-by-side layout confirmed except for graph history. Bounded Recorder history and improved Auto scale layout implemented in beta 4; graph curves and layout confirmed by the tester. Recorder-unavailable fallback remains an automated-test scenario.
5. Shared scene deletion implemented in beta 5 and confirmed by the tester. Per-device rotation setup implemented in beta 6; hardware rotation showed mixed frames and premature clock flash. Beta 7 separates navigation and adds atomic scene updates with a finite handoff margin; the tester confirmed the revised UI and glitch-free transitions on hardware. Beta 8 persists rotation enable state and restores enabled playlists after restart; restart restoration and manual off persistence confirmed by the tester; verify delayed ESPHome availability and independent multi-device operation.
6. Beta 9 clock appearance confirmed by the tester; retain as Digital Glow. Beta 10 adds a separate segmented glass VFD inspired by physical VFD modules. Beta 10 was tested on hardware and showed aliasing on electrode edges. Beta 11 adds borderless VFD artwork via the existing tile pipeline; verify source upload, firmware build, flash/heap usage, appearance, brightness, saved selections and scene transitions. Beta 11 appearance was confirmed on hardware. Beta 12 implements VFD Matrix; the 60-glyph build failed the application partition check (2,070,167-byte image estimate, 1,237,319 packed artwork bytes). Beta 13 removes twelve original glyphs; the tester subsequently viewed the matrix face on hardware and rejected its appearance. Beta 14 removes the matrix face and source PNGs while retaining the flash savings from beta 13. Beta 15 removes the legacy Nixie Info Orb menu entry and migrates saved clock indices to stable render IDs. The tester confirmed the cleaned-up beta 15 menu on hardware. Beta 16 adds Retro LED with twelve artwork files; verify the new application partition fit, appearance, preference restoration and scene transitions.

These are planned acceptance gates, not claims of completed work.

## Non-goals initially

New PCB, mandatory external services, LVGL, arbitrary on-device scripting, auto daily builds and distribution of unverified third-party Nixie graphics. Preserve the original form factor and keep the original clock use case central.
