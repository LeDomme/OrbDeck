# OrbDeck changelog

## 1.0.0 — Stable release

### Highlights since v0.6.1

- Back up and merge the complete saved configuration: scenes, rotations, reusable API source definitions and device rotation assignments, with conflict handling and entity/device remapping. Credentials and live device state are excluded.
- Manage devices directly in the Designer; drag and drop orb slots and rotation steps; remember the current selection when switching tabs.
- Configure conditional rotation steps using entity states, attributes and numeric ranges; restart an active rotation after saving effective changes.
- Add a standalone Countdown widget, native date/time controls, reusable scene templates, and expanded Text and Multi-Orb Text formatting.
- Select from 7,447 locally rasterized Material Design Icons (MDI 7.4.47), alongside the original sensor symbols. Only the selected mask is transferred to firmware.
- Use the Designer and companion in English, German, French, Spanish, Italian, Dutch or Polish.
- Finish a focused code/security review with transport, import-validation, privacy and CI hardening.

### Upgrading

- Upgrading from v0.6.1 or earlier: update the OrbDeck firmware via ESPHome Device Builder and the Home Assistant integration to v1.0.0 to use all new features. New installations can use `ref: stable`, or pin `ref: v1.0.0`.
- Prerelease testers only: the v1.0.0-beta.13 and v1.0.0-rc.1 firmware sources and artwork are unchanged in v1.0.0. Devices already running either of those firmware versions do not need an immediate reflash. Update the integration to v1.0.0 and use the stable channel for future firmware builds.
- Existing saved scenes, rotations and sources remain compatible. Portable configuration formats 1–6 are readable. Before downgrading, remove incompatible features or restore a matching backup. Keep API credentials in Home Assistant, not portable configuration files.
- The RC passed [full manual validation](https://github.com/LeDomme/OrbDeck/actions/runs/50490325359) and [CodeQL](https://github.com/LeDomme/OrbDeck/actions/runs/50441804068). See the [roadmap](docs/roadmap.md#final-release-acceptance) for the hardware diagnostics, shortened observation period, acceptance evidence and remaining limitations.

## 1.0.0-rc.1 — Release stabilization

- Complete focused code and security review. Tighten network destination and credential-echo validation, reject malformed Unicode in external API values and portable configuration, cap rule validation before iteration, and minimize sensitive data in background logs.
- Add targeted host regressions for API transport safeguards, import validation, and diagnostic privacy; pin the existing CI actions to their verified upstream commits.
- Keep layout and transport schemas, stored IDs, and beta.13 firmware/clock artwork unchanged. Exact-commit full CI and CodeQL passed, including both OTA application partition checks. No stable release or channel movement until owner approval.

## 1.0.0-beta.14 — Multilingual OrbDeck

- Translate Designer controls, help, dialogs, templates and common validation/feedback, native configuration, companion entity names and actions into English, German, French, Spanish, Italian, Dutch and Polish (#50).
- Follow the HA profile locale in the Designer, load local catalogs on demand with English fallback, keep saved IDs, names, drafts and portable schema stable. Auto Date widget weekday/month labels follow the HA system locale; fixed firmware messages and raw technical diagnostics remain unchanged.
- Companion-only update: keep beta.13 firmware. Catalog completeness, placeholder integrity, locale switching and date payload bounds have host regression coverage. Manual validation (Gitleaks, host regressions and ESPHome config) and CodeQL passed. Owner accepted the German Designer and appearance on 2026-12-19; PR #54 merged. Other locale/native edge cases and native-speaker review have not independently been verified.

## 1.0.0-beta.13 — Material Design Icons

- Add 7,447 locally bundled MDI 7.4.47 sensor symbols using HA's native icon picker and manual name entry. Original 12 symbols and stable IDs remain unchanged (#26).
- Deliver only selected 24×24 monochrome masks through bounded existing scene/notification arrays and a new advertised per-widget action. Match Designer raster rendering; older firmware falls back to plain sensor values.
- Preserve canonical names, apply existing accent/threshold colors, support scene v4 and configuration bundle v6 only for MDI selections. Include pinned source hashes, generator and upstream/Apache-2.0 licenses.
- Local host tests cover every catalog mask, layout parity, validation, atomic rollback, fallback, notifications and portable configuration. Full manual validation (including firmware compilation, both OTA slot checks and secret scan) and CodeQL passed. Owner confirmed physical MDI rendering matches the Designer on 2026-12-19; PR #53 merged. Runtime heap and detailed edge-case acceptance remain final release checks.

## 1.0.0-beta.12 — Text size usability

- Reduce Medium and Small text scale caps to 6 and 4 (approximately 42 and 28 pixels tall) for visible differences on ordinary labels such as TEST. Auto still uses the largest fit. Update preview and firmware together; saved settings and portable file versions remain unchanged.
- Full manual CI, both OTA partition checks and CodeQL passed. Owner compiled, updated OTA and accepted the revised sizes on 2026-12-19; PR #52 merged.

## 1.0.0-beta.11 — Expanded text formatting

- Add Text alignment, size and line limit, plus Multi-Orb Text alignment, scroll mode and speed (#25). Match browser preview and firmware and retain legacy defaults.
- Reuse the atomic scene transport and existing storage. Detect new firmware capability and degrade gracefully on older devices; preserve scene notifications, rotation and direct text notification defaults.
- Portable scene v3 and configuration bundle v5 carry non-default formatting. Older scene files and backups remain supported.
- Full CI including firmware compilation and OTA partition sizing passed. Owner reported successful OTA and functional text formatting, but found the initial size caps ineffective for TEST; confirmed visible differences with OK and requested revised caps.

## 1.0.0-beta.10 — Reusable scene templates

- Add local Room climate, Weather, Energy and 3D printing templates in Scenes (#24). Map actual HA entities with the native selector, share a role across related widgets, and choose the remaining-duration unit for printing.
- Show missing sources and optionally leave unmapped displays disabled/black. Create a uniquely named editable new draft; ordinary validation, saving and export remain unchanged. No template automatically saves, overwrites or activates a scene.
- Companion-only update. No storage/protocol/firmware changes; manual validation and CodeQL passed, owner accepted on 2026-12-18.

## 1.0.0-beta.9 — Countdown picker alignment and scene selection

- Align native fixed countdown date and time inputs under matching external labels; wrap on narrow screens.
- Start the Scenes tab without selecting an existing configured scene, retain scene/orb selection when switching tabs, and open the untouched empty Default scene immediately for first-time setup. Confirm discard of unsaved drafts before leaving; do not activate or change any device scene.
- Companion-only update. Manual validation and CodeQL passed; owner accepted the picker alignment and normal editor behavior. Automatic first-installation onboarding has host test coverage only; a real fresh HA installation was not tested.

## 1.0.0-beta.8 — Countdown and widget selection usability

- Use Home Assistant's native date and time selectors for fixed countdown targets. Preserve explicit UTC offsets and existing saved values; retain manual ISO input for advanced use and unavailable native selectors.
- Alphabetize widget type names within their categories, keeping Disabled first; physical orb ordering and stable kind IDs are unchanged.
- Companion-only update. No storage/protocol/firmware changes; manual validation passed. Owner requested picker alignment and consistent Scenes selection in the follow-up.

## 1.0.0-beta.7 — Standalone Countdown widget

- Add four countdown sources: HA timer, timestamp entity, fixed ISO date/time and numeric remaining duration with explicit units (#23). Handle paused, idle, elapsed, invalid and unavailable states; use HA timezone for naive dates and reject ambiguous times.
- Reuse the sensor renderer and existing scene transport; update time-derived regular slots about once per second with deduplication. Notification scenes retain the existing heartbeat. No firmware changes.
- Add native configuration, Designer live preview, scene file v2 and full configuration v4 only when countdown widgets are present. Older files remain supported. Remove countdown widgets or restore a matching backup before downgrade.
- Reject ISO 24:00 and overflowing time components explicitly, consistent with the Designer across Python versions. The initial CI exposed a datetime parsing difference; [repeat manual validation](https://github.com/LeDomme/OrbDeck/actions/runs/50354409516) passed and the owner reported functionality working, with the editor refinements above requested.

## 1.0.0-beta.6 — Consistent Data Sources selection

- Match the Rotation tab: start Data Sources with no selection, retain the last saved source across Designer tab changes, and clear the selection when the source is deleted or no longer exists. New/duplicate drafts still require explicit save or discard; no automatic API requests or changes.
- No backend or firmware changes. Host regression, [manual validation CI](https://github.com/LeDomme/OrbDeck/actions/runs/50348655830), Gitleaks and CodeQL passed. Owner confirmed the selection behavior; PR #48 merged and #22 closed.

## 1.0.0-beta.5 — Rotation usability follow-up

- Start the Designer Rotation tab with no selection; retain the last saved selection across internal tab changes, preserving unsaved-change guards. Accept six-digit HEX input with or without a leading hash in the shared color dialog.
- Add a collapsible HA-style condition editor with State / Numeric state, optional scalar attributes, independent lower and upper limits sourced from fixed numbers or other entities, and optional equality. Legacy comparisons retain their exact semantics.
- Restart previously enabled affected rotations on successful changes to effective steps (including assignment/import); offline or initial-delivery failures stay pending when the new playlist is valid. Disabled rotations stay off and playlists below two steps stop. Preserve atomic epoch protection against interrupted saves and stale enable intent.
- Export v3 configuration bundles only for extended conditions; import v1, v2 and v3, including threshold entity remapping. Stop affected rotations and remove incompatible conditions or restore a matching backup before downgrading.
- Host regression passed: 170 Python tests, three frontend JavaScript programs and ten C++ host programs. [Manual validation CI](https://github.com/LeDomme/OrbDeck/actions/runs/50342319455), Gitleaks and CodeQL passed. Owner confirmed the improved editor appearance and requested the matching Data Sources selector; detailed remaining practical checks were not individually reported. No firmware changes.

## 1.0.0-beta.4 — Conditional rotation steps

- Add one optional bounded HA entity condition to any rotation step: exact state equality/inequality or finite numeric threshold comparisons (#22). Missing, unknown and unavailable states never match; check at entry, allow a displayed step to finish.
- Skip false steps immediately within one bounded scan. If none match, show the base clock, keep rotation enabled, report waiting status and retry after five seconds without repeating the display clear. Retain the existing notification, device isolation, disconnect and activation-epoch semantics.
- Add native entity selection, raw state hint and comparison editing; preserve conditions through reordering, duplication, save/restart, portable configuration export/import and entity remapping. Conditional bundles use version 2; unconditional exports remain version 1. Older companions ignore conditional fields; remove conditions or restore a pre-beta.4 backup before downgrade.
- Host regression, [manual validation CI](https://github.com/LeDomme/OrbDeck/actions/runs/50200301977) and CodeQL passed. Owner reported functionality working and requested the follow-up refinements. No firmware changes.

## 1.0.0-beta.3 — Drag-and-drop editing

- Swap complete independent widget configurations in the five-orb preview and move complete rotation steps to a target position (#21). Mouse/touch grips, drop-target feedback, long-playlist edge scrolling and keyboard-accessible arrow buttons.
- Keep selection and editor preferences attached to the moved widget. Disable swapping for Multi-Orb layouts. Reordering edits only the draft; the existing save, catalog revision and activation paths are unchanged.
- Companion-only update; no firmware or storage changes. Host regression, [manual validation CI](https://github.com/LeDomme/OrbDeck/actions/runs/50195139930) and CodeQL passed. Owner confirmed the practical checklist on 2026-12-18; separate touchscreen use was not explicitly reported. PR #47 merged.

## 1.0.0-beta.2 — Devices tab

- Add an administrator-only Devices view showing independent connection status, actual native presentation, selected scene, rotation assignment, enable/pending status and active step (#20).
- Activate saved scenes by stable ID, return to clock, assign/start/stop rotations using existing dispatch and catalog paths. Provide separate companion/native device links; block ambiguous device matches and stale status controls.
- No firmware changes. Host validation, [manual validation CI](https://github.com/LeDomme/OrbDeck/actions/runs/50190481449) and CodeQL passed. Owner accepted the Devices tab on both units on 2026-12-18, including scene/rotation controls and offline detection. PR #46 merged.

## 1.0.0-beta.1 — Configuration backup and import

- Add an administrator-only Backup tab for portable full configuration export and non-destructive import with entity/device mapping and confirmation (#19).
- Combine private API source and scene catalog persistence under one lock and atomic write; retain the old source store as a recovery snapshot. Imported protected sources wait for new HTTP headers.
- Existing firmware and single-scene exports are unchanged. Host regression and [manual validation CI](https://github.com/LeDomme/OrbDeck/actions/runs/50185117442) passed on implementation commit `58303ad` (143 Python tests, frontend/C++ checks, Gitleaks and ESPHome config validation; firmware compilation skipped). Owner accepted the beta on 2026-12-18: complete export, unchanged identical imports, restoration of removed items only, scenes/rotations/API definitions, device assignments and restart persistence. Separate cross-instance mapping and protected-header re-entry were not explicitly reported as practical tests (host-covered). No firmware update is required.

## 0.6.1

Companion-only maintenance update; the v0.6.0 firmware remains compatible and does not need reflashing.

- Bind saved rotation activation to the effective playlist's per-device epoch. An interruption between catalog and entry-option writes no longer restores a changed playlist using stale activation intent. Preserve legacy activation on normal restart.
- Validated with 132 Python regression tests and frontend/C++ host checks. The owner confirmed all seven practical acceptance tests on v0.6.1-beta.1 with two devices on 2026-12-16.

## 0.6.0

Validated on the existing installation; release approved by the owner on 2026-12-16.

### Highlights since v0.5.0

- Export and import named scenes as portable JSON files.
- Add Multi-Orb Progress, Text, Value and Graph layouts across all five displays, including scrolling text; add the single-orb Text widget.
- Unified temporary notifications with per-device IDs, text or saved scenes, priority, expiry and explicit dismissal. Notifications overlay normal rotation rather than restarting it.
- Reusable public web API data sources with native Home Assistant sensor entities and optional HTTPS authentication headers.
- Shared named rotation library, independent per-device assignments and consistent OrbDeck Designer controls.
- Independent Analog Clock widgets, calendar countdown/agenda/event count, date month overview and explicit Activate scene control.
- Stable firmware update channel, rewritten Home Assistant-first user guides and complete original hardware manufacturing archive.

### Upgrading

Back up Home Assistant and the ESPHome device configuration. Update firmware and companion together to use all new features. Keep the existing device name and credentials. Existing scenes and rotation options are migrated into the shared libraries without deleting archived entry data. Replace obsolete beta notification actions with the native OrbDeck notification actions. See the [user guide](docs/home-assistant.md) and [firmware update guide](docs/device-builder.md).

### Stabilization

- Suppress echoed API credentials before text trimming or numeric conversion, as well as after conversion.
- Keep all-day countdowns on the same calendar date as Next event, even when a provider includes a time-zone offset. Reject unrepresentable timed dates without interrupting rendering.
- Add focused regression cases for both fixes (127 Python tests and full host regression passed).
- Lock scene editing during save, import, delete and reload to prevent losing edits while the server responds. Add asynchronous scene save and calendar preview cache regression cases. Host regression and ESPHome configuration validation passed.
- Add migration regressions for scene-ID collisions, deleted scenes and failed catalog writes; 129 Python tests and all frontend/C++ programs passed. Verify hardware archive against upstream blob hashes and add repository secret scanning.
- Physical notification expiry, disconnect/reconnect, priority preemption, dismissal during rotation and HA-restart rotation restoration passed on the owner's existing beta installation. Runtime heap follow-up remained stable within the observed test interval. Final full CI build, OTA update and companion RC installation passed. Extended multi-device/recovery/endurance and fresh-installation tests remain tracked for v1.0.0.

## 0.6.0 beta 14 — Month grid readability

- Use compact solid 3×5 digit glyphs for Month overview with eight pixels between adjacent two-digit dates and five pixels between rows. Narrow the current-day highlight and mirror firmware geometry in the designer preview.
- Preserve the existing device control order and all calendar behavior. Fix a host-only range-loop string copy warning. Isolated JS geometry/raster checks passed; full regression, build and physical verification pending.

## 0.6.0 beta 13 — Calendar views and scene activation

- Add Countdown, Agenda and Event count modes to Calendar, with Today, Tomorrow and Next 7 days for Agenda/count. Share bounded HA calendar.get_events queries between devices and admin preview; distinguish successful empty results from unavailable data. Preserve existing Next event behavior and custom titles.
- Add Monday-first Month overview to Date with highlighted current day, ISO week and localized English/German month and weekday abbreviations. Reuse existing widget storage for month and agenda; no new image assets or framebuffer. Older firmware falls back to the original layouts.
- Reduce Analog Clock location label by one pixel-font scale step in firmware and preview, leaving hands and dial unchanged.
- Add native Activate scene button on each companion device; reapply the selected scene, stop rotation, preserve notification priority. Existing scene select and Return to clock remain unchanged.
- Preserve imports from previous scene-file schemas. Isolated JS syntax and month/agenda raster checks passed; new Python/C++/JS regression tests added, complete host regression, ESPHome build, memory and physical validation pending.

## 0.6.0 beta 12 — Independent analog clock widgets

- Replace the beta 11 hybrid clock with an independent Analog Clock widget for any orb, mixed with sensors and other clocks. IANA time-zone selection, optional label, per-widget color and optional seconds hand. HA resolves DST-aware offsets on the existing heartbeat; firmware computes hands locally from UTC and redraws only changed clock panels.
- Retire hybrid render ID 11; saved selection falls back to Nixie. Existing six base faces and stable IDs are unchanged. Reuse existing widget storage/atomic transport, no new image assets or framebuffer. Expired clock widgets show STALE; older firmware shows UPDATE.
- Add preview and native form support, preserve legacy scene-file imports, and extend firmware/HA/JS regression tests. Isolated JS time-zone, DST and raster checks passed; On 2026-12-15 the owner confirmed all 15 beta 12 practical checklist items, including independent mixed-scene clocks, time zones, color/label, seconds-hand toggle, preview, brightness/night mode, rotation, notifications, scene export/import, existing base faces and beta 11 designer cleanup. Owner-reported application flash: 1717343/1835008 bytes (93.6%, 117665 bytes headroom); static DRAM: 62812/180736 bytes (34.8%). Compared with beta 11, +896 bytes flash and +40 bytes DRAM. Detailed host regression logs, runtime heap and extended DST/reconnect/multi-device tests were not separately supplied.

## 0.6.0 beta 11 — Analog clock and designer cleanup

- Add a procedural Analog clock face with center dial and outer digital digits, hour/minute/seconds hands, 12-hour AM/PM, invalid-time handling and existing brightness/night mode. Append render ID 11 without reusing retired IDs or changing saved face mappings. Only the center is time-dirty every second; no image assets or extra framebuffer.
- Rename the sidebar and panel header to OrbDeck Designer, preserving the URL and integration/device names.
- Remove device assignment controls and the designer-only assignment command. Use the native Rotation select and Scene rotation switch on each device; retain read-only usage information and deletion protection.
- Isolated C++ analog geometry/time test and simulated frontend editor interactions passed. On 2026-12-15 the owner reported a successful firmware build and acceptable appearance of the hybrid Analog face. Owner-reported application flash: 1716447/1835008 bytes (93.5%, 118561 bytes reported headroom); static DRAM: 62772/180736 bytes (34.7%). Compared with beta 7, +1444 bytes flash and unchanged static DRAM. The owner clarified that the original intent was an independent single-orb analog clock widget, optionally displaying other time zones alongside sensor widgets, and requested configurable color. No separate confirmation of the remaining beta 11 checklist, runtime heap or detailed host test output was supplied.

## 0.6.0 beta 10 — Shared rotation library

- Add a shared named rotation catalog with create, duplicate, rename, edit and delete, explicit save/revision checks, usage information and per-device assignment. Native HA Rotation selects expose the saved names while assignments persist stable IDs.
- Migrate valid legacy playlists once, remap scene IDs and reuse identical ordered playlists; retain original options and enabled preferences. Empty or invalid playlists become unassigned.
- Prevent deletion of assigned rotations and prune deleted scene references. Effective playlist changes stop affected rotations and clear reachable running overrides, without changing unrelated devices or notification priority. Renames preserve assignments and playback.
- Remove the old native per-device playlist form. No firmware changes. JavaScript syntax and simulated editor interaction tests passed; new Python migration/catalog tests added. On 2026-12-15 the owner confirmed beta 10 functionality and completed all 17 practical checklist items, including migration, rotation selection, restart persistence and notifications. Actual multi-device operation and detailed final host regression output remain unverified.

## 0.6.0 beta 9 — Consistent editor design

- Share panel headings, primary save/discard action bars and accessible feedback across Scenes, Rotation and Data Sources, preserving the existing scene workflow.
- Reorganize Data Sources into library, connection, compact expandable sensor fields and separate test response panels. Add New / Duplicate / Delete source controls; duplicated drafts have fresh field identities and do not copy headers. Collapse advanced HTTP settings by default, invalidate stale test results on edit and show errors beside Save source.
- Separate the current per-device rotation selection from playlist editing with consistent controls and validation feedback. Named shared rotations remain planned for beta 10.
- No backend data-model, API transport or firmware changes. JavaScript syntax and simulated source/rotation view interactions passed; On 2026-12-15 the owner confirmed beta 9 functionality and checked all 14 practical acceptance items, including API failure, recovery after correcting the endpoint, HTTP headers/authentication and existing scene/rotation operation. Automatic recovery on an unchanged endpoint and full host regression output were not separately verified.

## 0.6.0 beta 8 — Reusable API data sources

- Add shared Data Sources admin editor for public HTTP(S) GET, JSON/plain-text formats, field discovery, selected value preview, explicit save/delete and optional HTTPS headers.
- Expose stable native HA sensor entities for configured numeric/text fields; one bounded request per source per interval, shared by every widget/device, with unavailable/recovery handling and private configuration storage. No firmware change or new widget protocol.
- Restrict destinations to public validated DNS/IP answers on standard ports; disable redirects/proxies, bound response size, timeout, concurrency and polling, keep headers write-only. Local APIs, arbitrary query credentials and provider-specific authentication flows deferred.
- Group widget types by purpose in the designer and align the native form order without changing saved kind IDs.
- JavaScript syntax and isolated widget-group checks passed. Added dependency-free Python configuration, resolver and polling tests and JS ordering regression. On 2026-12-15 the owner reported successful practical operation of beta 8, including the new Data Sources view, sensor creation and grouped widget selector. The supplied Open-Meteo screenshot shows two registered sensors with numeric values and an OK update status. API failure/recovery and HTTP header handling were explicitly not tested by the owner; keep these open for the next validation gate. Detailed final host regression output was not supplied. No firmware changes.

## 0.6.0 beta 7 — Single-orb Text widget

- Add a Text widget for static messages or HA entity states, up to 32 glyphs, automatic circle-aware sizing and up to four wrapped lines, configurable RGB color and matching browser preview. Preserve normal words; wrap very long words and truncate longer states with an ellipsis.
- Reuse the existing graph buffer and atomic scene payload, including scene notifications; no new framebuffer or persistent firmware storage. Older firmware displays shortened text through Large value or Sensor.
- Switch the notification scene selector from custom-value mode to the standard dropdown with unchanged stable IDs; add the Message template hint. Saved/reopened action UI must be verified on HA.
- JavaScript syntax and isolated text-layout/raster smoke checks passed. Owner confirmed successful operation and marked all 14 practical checklist items complete on 2026-12-15, including static/dynamic text, wrapping, color, preview, unavailable state, scene export/import, rotation, scene notifications and both notification UI corrections. Owner-reported firmware build: static DRAM 62772/180736 bytes (34.7%), flash 1715003/1835008 bytes (93.5%, 120005 bytes reported application partition headroom). Detailed final host regression output, runtime heap and scene-rename behavior were not separately supplied.
- Owner requested a clearer widget-type ordering in the next beta, not a separate release. Group independent widgets logically, keep Disabled easy to find, and keep Multi-Orb types together at the end; consider category headings in the designer and a matching order in the native options form. Preserve all stored kind identifiers, existing scene files, and firmware enum values. Verify selection, save/reopen and import/export after the change.

## 0.6.0 beta 6 — Unified Notification System

- Register native OrbDeck automation actions for text or widget scenes, targeted per device, with IDs, colors, durations and four priorities. Dynamic scene selector uses stable catalog IDs; no notification editor.
- Keep a bounded volatile queue in HA, resume the next valid notification on expiration or dismissal, and continue normal selection/rotation. Render in an independent firmware widget bank with a renewable maximum 30-second lease.
- Firmware follow-up: use indexed access for notification tokens to support ESPHome StringRef (no data() member); add a bounded string-view regression. Owner confirmed the corrected ESPHome build and installation on 2026-12-14.
- Remove the old temporary show buttons and five-character ESPHome notification actions; keep internal base/rotation transport. Physical dismissal suppresses the current presentation token, not the HA queue. Update firmware and companion together. Owner confirmed successful firmware compilation/installation and companion update with the StringRef correction on 2026-12-14, and reported all practical notification tests completed successfully on 2026-12-15. The final host regression output, flash/static RAM figures and runtime heap measurements have not been supplied. Owner reported two non-blocking automation editor presentation issues: after saving, the Widget scene selector displays the raw scene ID instead of the selected scene title; the Message field description lacks a note about HA template support. Address both alongside the next scoped beta, not in a separate release. Preserve stable scene IDs in automation data and verify the saved/reopened selector resolves the title, including scene renames. Verify the Message field explains HA templates (YAML mode). Root cause of the selector presentation issue is not yet verified.

## 0.6.0 beta 5 — Multi-Orb Graph

- Add one five-panel graph with shared Recorder history, one scale, equal time segments and matched adjacent endpoint heights. Center shows current value and unit.
- Reuse existing graph buffers and atomic scene transport; add a capability action with center-only fallback. Keep independent graph widgets and saved scene IDs unchanged.
- Match browser rendering and share graph controls, validation and scene export/import. Owner confirmed all eleven practical checklist items on 2026-12-13: widget selection, five-panel Recorder curve, adjacent segment continuity, automatic and fixed scaling, center value/unit, threshold colors, preview/device parity, save/export/import, scene rotation and regression checks of independent graphs and marquee. Detailed final host regression, firmware build size and runtime heap measurements have not been supplied; no-history/unavailable handling and alternate-firmware fallback were not separately confirmed.

## 0.6.0 beta 4 — Multi-Orb Text marquee

- Raise static and dynamic Multi-Orb Text to 32 glyphs. Automatically scroll longer messages one glyph every 500 ms with a three-space gap; preserve short centered text.
- Animate locally in the firmware using the existing render cadence and reusable graph storage; TTL renewals do not restart the text. Match browser preview; old firmware shows the first five glyphs.
- Preserve scene format and rotation transport. Firmware and companion updates required for scrolling. Owner confirmed beta 4 functionality on 2026-12-13, including long-text export/import after refreshing the cached browser frontend. The initial five-character input limit was resolved by refreshing the frontend; no additional code change was required. The initial host run passed 86 Python tests, JavaScript syntax and both JavaScript test programs, and eight C++ programs; the ninth had a duplicate local variable name corrected in `5861f541778920e2031b4d5e6528019a3e761d2e`. Final host rerun output, firmware build size and runtime heap measurements have not been supplied.

## 0.6.0 beta 3 — Multi-Orb Text and Value

- Add five-panel text (static or entity state) and numeric layouts with shared settings, blank padding, five-glyph bounds and matching preview.
- Center text, right-align numbers, reduce decimal precision to fit and display OVFL when necessary. Numeric threshold colors apply across all panels; missing data is explicit.
- Rename Spanning progress (all 5) to Multi-Orb Progress without changing stored kind or firmware action IDs. Generalize shared configuration validation to all three Multi-Orb types.
- Reuse existing Large value, empty and atomic scene actions; no firmware change. Host and owner validation pending.

## 0.6.0 beta 2 — Spanning progress

- Add a coordinated five-orb progress scene with one HA source, synchronized configuration, normalized center percentage and matched firmware/browser segment geometry.
- Reuse the existing slot storage and atomic scene payload; add a capability action with ordinary progress fallback on older firmware. Keep independent scenes and rotation IDs unchanged.
- Validate identical spanning configurations on save/import and in the native options form. Owner confirmed all nine practical acceptance checks on 2026-12-13, including synchronized settings, 0/20/50/72/100% rendering, preview/device parity, threshold colors, save/export/import, scene switching, rotation and unavailable entity handling. Firmware compiled and was exercised successfully: flash 1709883/1835008 B (93.2%, 125125 B reported headroom), static DRAM 62204/180736 B (34.4%). Compared with v0.5.0, +632 B flash and +40 B static DRAM. Detailed host regression output and runtime heap measurements were not supplied.

## 0.6.0 beta 1 — Portable scene files

- Export a saved scene to versioned JSON and import it as a new validated draft without changing existing scenes or rotations.
- Resolve duplicate names with numbered suffixes; retain the normal revision check and explicit save step. Bound file size and reject malformed or unsupported formats.
- Add host and frontend regression assertions. Companion-only change; owner confirmed all seven practical acceptance checks on 2026-12-13. Detailed host regression output was not supplied.

## 0.5.0 — Widget extensions

- Improve lossless clock artwork compression without changing source pixels or the OTA layout.
- Add current weather and daily forecasts, date/day-of-week and current/next calendar event widgets.
- Add optional sensor symbols and large-value displays with matching designer previews and legacy firmware fallbacks.
- Preserve the selected orb after saving; improve validation, error navigation and save feedback visibility.
- Owner confirmed the large-value display, selection retention and beta 13 save feedback on 2026-12-11. Owner-reported final validation on 2026-12-11 at `9b141eb3363653fee96239ca1a39053c0b2f83da`: 78 Python tests, JavaScript syntax check, both JavaScript test programs and all nine C++ host test programs passed. Firmware compiled and was flashed successfully. Flash 1709251/1835008 B (93.1%, 125757 B reported margin before padding); static DRAM 62164/180736 B (34.4%). Runtime heap and extended validation were not measured.

## 0.5.0 beta 13 — Save feedback visibility

- Show scene-save errors and success directly above the save controls; retain top status.
- Highlight the affected orb and settings panel in red, preserving feedback through rerenders and clearing it on edits or a new draft.
- Record beta 12 navigation feedback. Companion only; owner confirmed the improved feedback in the browser. Final host regression pending.

## 0.5.0 beta 12 — Designer validation

- Select the affected orb on configuration errors and report reload failures after a successful save separately.
- Strengthen shared entity ID, bounded text, graph settings and status-rule validation; test mixed-widget scene roundtrips.
- Record beta 11 Water acceptance. Firmware unchanged; host and owner validation pending.

## 0.5.0 beta 11 — Water symbol refinement

- Use the exact humidity droplet centered without the percent sign for Water, preserving the existing symbol ID and storage.
- Keep firmware and designer bitmap masks identical; add an exact shape regression assertion. Host, build and physical validation pending.

## 0.5.0 beta 10 — Large values and designer refinements

- Add a minimal Large value widget with optional unit, threshold-colored value and legacy sensor fallback.
- Redraw Humidity and Water symbols with clearer shapes while preserving IDs and storage.
- Keep the selected orb when saving the same scene in the designer.
- Record beta 9 functional feedback. Host, firmware build and physical validation pending.

## 0.5.0 beta 9 — Optional sensor symbols

- Add twelve original monochrome symbols for Sensor widgets, with a matching designer preview and native selector.
- Keep existing scenes unchanged by default; support threshold colors, atomic scenes and legacy firmware fallback.
- Record beta 8 owner acceptance and build memory. Host and device validation of beta 9 pending.

## 0.5.0 beta 8 — Calendar title refinement

- Replace abrupt calendar title truncation with a single ellipsis glyph after at most nine characters; retain short titles unchanged.
- Clarify the existing optional custom title field. Whitespace-only overrides use the event title.
- Extend firmware and designer bitmap fonts with the ellipsis glyph, including legacy ASCII-dot fallback and atomic scenes.
- Add glyph decoding, title truncation, preview and dispatcher regression coverage. Host, build and device validation pending.

## 0.5.0 beta 7 — Calendar widget

- Add a Calendar widget for a HA calendar entity's single current or next event with bounded title, local start time/date and all-day support.
- Optional fixed label hides the event title; no description or location is forwarded. Missing data shows NO DATA.
- Use existing sensor renderer and matching designer preview, no additional calendar polling or firmware changes. Host and device validation pending.
- Record owner acceptance of beta 6 date widget.

## 0.5.0 beta 6 — Date and weekday

- Add an entity-free Date widget with weekday, day/month and year in the existing sensor layout.
- Use HA timezone and optional German/English weekday language, with matching designer preview and native configuration.
- Keep firmware unchanged; add host tests for date configuration, delivery and preview timezone. Host and device validation pending.
- Record owner acceptance of beta 5 daily forecasts.

## 0.5.0 beta 5 — Daily weather forecasts

- Add a per-orb Weather period selector for current weather, today, tomorrow and the day after tomorrow.
- Fetch bounded daily forecast data through Home Assistant, match local dates, share a ten-minute cache between devices and designer, and show NO DATA for missing forecasts.
- Keep beta 4 firmware and widget layout unchanged. Add forecast selection, cache, dispatcher, configuration and preview tests. Host and real-provider validation pending.
- Record owner acceptance of beta 4 weather spacing.

## 0.5.0 beta 4 — Weather spacing refinement

- Move the weather temperature unit six logical pixels down on firmware and in the editor preview, based on owner feedback. Keep all other layout and data behavior unchanged.
- Extend host layout tests for weather bands and unit separation. Build and visual acceptance pending.

## 0.5.0 beta 3 — Current weather

- Add a Weather widget using HA current condition, temperature and temperature unit, with original procedural condition icons and mirrored editor preview.
- Preserve the existing scene API and bounded widget storage, TTL, brightness and rotation. Older firmware receives a plain sensor fallback.
- Add native/editor configuration and tests; build and hardware acceptance pending. Forecasts remain the next weather task.
- Record beta 2 owner acceptance and complete packed-artwork measurement: 850163 B vs 921596 B stable; firmware flash 1704463/1835008 B, static DRAM 62020/180736 B.

## 0.5.0 beta 2 — Larger lossless artwork blocks

- Compress 24 output lines per indexed block while retaining 12-line SPI transfers and identical pixels/palettes.
- Increase the default indexed buffer by 1280 B; retain the shared RGB565 buffer and partition layout.
- Partial offline comparison (24 VFD and Retro LED source images): 28443 B packed savings versus beta 1. Complete artwork measurement and hardware verification pending.

## 0.5.0 beta 1 — Lossless artwork compression

- Compare the original LZ4 encoder with deeper match search and lazy parsing; keep the smaller block per tile.
- Preserve all source artwork, indexed pixels, palettes, resolution, decoder, display behavior and OTA layout. No new dependencies.
- Add a read-only complete-artwork compression comparison and codec regression coverage. Owner installed firmware: 6832 B linked flash saved versus 0.4.0, unchanged static RAM. Separate artwork comparison and physical appearance confirmation not supplied.

## 0.4.0 — Clock controls and shared scenes

- Shared Home Assistant scene library, visual scene and rotation editor, firmware-matched previews, Recorder-backed graphs, persistent rotation enable state and atomic widget transitions.
- Six clock designs, including VFD and Retro LED, with stable face IDs and automatic local artwork preparation.
- Persistent automatic night mode, configurable short/long button actions, independent Digital and Digital Glow RGB colors, and configurable clock colon.
- Separate 30-second Display Test diagnostic; existing override API retained.
- Final firmware is identical to accepted beta 21. Owner-reported build: flash 1775839/1835008 B (96.8%), static DRAM 60740/180736 B (33.6%). Feature-by-feature physical acceptance on one installation and final diagnostic smoke test are complete. The owner confirmed 58 Python tests, both JavaScript scripts and all nine C++ test programs passed on the release checkout and published v0.4.0.
- Known validation limits: extended endurance, blank-device USB installation/recovery, multi-device operation and controlled legacy companion migration are deferred by the owner. Back up HA before migration. No automatic release or CI run is triggered by this preparation.

## 0.4.0 beta 21 — Display diagnostics cleanup

- Remove Test Pattern from the normal clock select and button navigation; retain its render ID, renderer and legacy override API.
- Add a native diagnostic Display Test button with a 30-second override and automatic return to the saved clock.
- Preserve stable face preferences and correct historical index migration independently of menu order. A saved diagnostic base face falls back to Nixie.
- Update the user manual and adopt the owner-approved reduced release gate. Extended endurance, fresh-device, multi-device and exhaustive migration/reconnect testing are deferred, not passed.
- Extend host scene-state regression coverage. The owner confirmed all five final beta smoke-test items and supplied successful build memory figures (see v0.4.0 above).

## 0.4.0 beta 20 — Configurable colon

- Add a persistent native Clock Colon select with Blinking (default), Steady and Off modes for all clock faces.
- Hide the entire colon in Off mode while retaining supported AM/PM. Preserve the existing unsynchronized display except when Off is selected. Keep widgets, notifications and Test Pattern unchanged.
- Reuse the existing artwork and dirty detection; steady and hidden modes avoid second-driven center redraws. No new artwork or buffers.
- Host colon-mode tests passed. The owner confirmed all ten feature acceptance checks and supplied build figures: flash 1775571/1835008 B (96.8%), static DRAM 60716/180736 B (33.6%). Runtime heap and comprehensive stabilization remain outstanding. All planned 0.4.0 functional additions are now accepted. No companion behavior changes.

## 0.4.0 beta 19 — Configurable clock colors

- Add independent persistent virtual RGB controls for Digital and Digital Glow. Off restores the exact original palette; on uses the chosen RGB and intensity.
- Preserve layered Digital Glow geometry, global/night brightness, all artwork faces and other scene colors. Redraw only when the effective face's color changes. No extra artwork, GPIOs or display buffers.
- Pure host color and original-palette regression tests passed. The owner completed the ten-item feature acceptance checklist and reported a successful build: flash 1775239/1835008 B (96.7%), static DRAM 60660/180736 B (33.6%). Runtime heap for beta 19 was not supplied; extended regression and stabilization remain pending. No companion behavior changes.

## 0.4.0 beta 18 — Configurable physical buttons

- Add six persistent native action selects for the short/long press of the three original GPIO buttons. Keep existing short defaults; long presses default to None.
- Classify debounced presses at 800 ms and execute exactly once on release, with independent per-button state and rollover-safe timing.
- Share a local dispatcher and validated native API action for remote execution. Support brightness, clock navigation, night mode, time format, scene/notification clearing and redraw. Keep original GPIO entities, existing OTA layout and 60-second preference flush interval.
- Pure host gesture/action mapping tests passed. The owner confirmed functional hardware acceptance, including all nine user-facing checklist items. Runtime snapshot at 34 s uptime: free internal heap 105480 B, minimum 94292 B, largest block 102400 B and full redraw 308 ms. Exact flash usage remains unreported; detailed regression and long-term stability remain pending. No companion behavior changes.

## 0.4.0 beta 17 — Automatic night mode

- Add persistent native ESPHome night-mode enable, start/end time and 1–100% brightness limit. Defaults: disabled, 22:00–07:00, 30% (raised from 10% following initial hardware feedback).
- Evaluate local time on the existing render pass, including overnight intervals. Equal endpoints and invalid time disable the active interval. Apply the lower of normal and night brightness to all displays without changing the saved normal brightness.
- Add read-only active/effective-brightness diagnostics with change-only publication. No new artwork, buffer or transition-triggered flash writes.
- Host schedule and brightness tests passed, including the updated 30% fallback. Initial firmware ran on hardware; native controls, dimming, restoration and widget/notification dimming were confirmed. An initial night brightness persistence concern was resolved by the owner's subsequent successful retest. The tester subsequently confirmed operation with Wi-Fi blocked and supplied the build summary: flash 1760391/1835008 B (95.9%), static DRAM 59804/180736 B (33.1%). The 60-second preference flush interval remains unchanged by owner agreement; the owner confirmed persistence and accepted the night mode feature. Broader stabilization checks remain in the roadmap. No companion behavior changes.

## 0.4.0 beta 16 — Retro LED

- Add a red seven-segment clock face with twelve antialiased artwork files, dim inactive bars and subtle glow. Use the existing indexed LZ4 renderer and a procedural red fallback for special glyphs and AM/PM.
- Append a new stable render ID without reusing the removed VFD Matrix ID or altering existing clock preferences. Preserve other faces, brightness, time format, notifications and rotation.
- The beta 15 menu cleanup was confirmed by the tester on hardware. Beta 16 source artwork was committed in `b54ccce`; the tester confirmed the Retro LED appearance on hardware. Exact partition usage, heap measurements, and full preference/transition regression checks remain unreported.

## 0.4.0 beta 15 — Remove legacy clock option

- Remove Nixie Info Orb from the native Clock Face menu and override names; keep both approved Nixie styles and Test Pattern.
- Preserve remaining render IDs and the entity name. Migrate the legacy ESPHome index preference to a versioned stable render ID preference; removed or invalid selections fall back to Nixie.
- Keep all 36 project artwork files, brightness and clock format unchanged. Update explicit legacy automation values to Nixie. Build and on-device preference migration validation pending.

## 0.4.0 beta 14 — Remove VFD Matrix

- Remove the experimental matrix clock after the tester rejected its appearance on hardware. Delete its twelve source PNGs, build-time assets, fallback renderer and select option.
- Keep all remaining face indices, VFD, both Nixie artwork sets, Digital Glow, Digital, procedural legacy Nixie and Test Pattern. The original upstream artwork remains excluded. Automatic builds now encode 36 glyphs at unchanged quality.
- Choose another base face before upgrading; replace any rotation step or automation referencing VFD Matrix. The scene resolver falls back to Nixie for the removed index. Firmware build and flash measurements pending.

## 0.4.0 beta 13 — Remove upstream artwork for flash fit

- Remove the twelve original Info Orbs JPEGs, their download/cache logic and their generated arrays. Retain the legacy clock name/index with the existing procedural Nixie renderer; keep Test Pattern for diagnostics.
- Keep all 48 project PNGs, existing 160-pixel encoding, flash partitions and other faces unchanged. No new companion behavior or migration required.
- Beta 12 generated all 60 glyphs and linked the firmware, but failed the application partition check on the tested ESP32 (2,070,167-byte image estimate; 1,237,319 packed artwork bytes). New compilation and hardware validation pending.

## 0.4.0 beta 12 — VFD Matrix

- Add a borderless cyan dot-matrix clock with twelve generated source PNGs, using the existing indexed LZ4 tile pipeline. Append the new select index without changing other faces.
- Preserve the previous VFD artwork, Digital Glow, scene rotation, notifications, brightness and 12/24-hour settings. Use a procedural matrix fallback for special glyphs and the AM/PM center.
- The user confirmed the beta 11 VFD appearance on hardware. Beta 12 artwork upload, host tests, firmware compilation, partition fit and hardware validation remain required. No companion behavior changes.

## 0.4.0 beta 11 — VFD artwork

- Use twelve generated borderless VFD PNGs with soft cyan phosphor glow, subtle inactive electrodes and no glass reflections. Normalize to 240 × 240 source canvases and reuse the existing 160-pixel indexed LZ4 tile pipeline.
- Keep Digital Glow and saved face indices unchanged. Preserve procedural fallback for unsynced/blank glyphs, AM/PM center panels and optional local builds without VFD artwork.
- Automatic Device Builder builds require the complete new VFD set alongside the two Nixie sets. Source PNG upload, firmware compilation, partition fit, performance and hardware validation remain required before release.
- Beta 10 geometry was tested on hardware; visible stair-stepping motivated the artwork revision. No companion behavior changes.

## 0.4.0 beta 10 — Segmented glass VFD

- Retain the beta 9 renderer unchanged as Digital Glow at select index 5. Append VFD at index 6 with a separate render ID.
- Add a procedural smoked-glass, 14-segment-inspired clock with slanted tapered electrodes, split middle bars, visible inactive diagonal and center electrodes and layered cyan-white phosphor colors. Numeric digits use the existing seven-segment mask; additional electrodes are decorative and inactive.
- Keep brightness, 12/24-hour time, AM/PM, notifications and clock rotation. No additional artwork or framebuffer. Explicit automation values named VFD now choose the new face; use Digital Glow for the previous appearance.
- Add raster and face-selection regression tests. Firmware build, memory measurements and physical appearance remain pending. No companion behavior changes.

## 0.4.0 beta 9 — Procedural VFD clock

- Add a cyan-green vacuum-fluorescent-inspired clock with layered beveled segments, dim inactive bars and a glowing blinking colon. Supports 12/24-hour time, AM/PM and software brightness.
- Append the VFD choice without changing existing persisted clock select indices or internal notification/widget face IDs. Support native temporary VFD overrides and clock rotation steps.
- Render using simple fixed geometry, without additional artwork, framebuffers or dynamic allocations. Host geometry and scene compatibility tests added. Beta 9 appearance confirmed on hardware by the tester, who requested a more authentic segmented VFD; exact memory measurements were not supplied.
- Beta 8 restart restoration and manual off persistence confirmed by the tester. No companion behavior changes in beta 9; the version is aligned with the firmware release.

## 0.4.0 beta 8 — Persistent rotation enable state

- Remember the enabled/off state independently for each OrbDeck config entry; keep the runtime step and timer volatile.
- Restore enabled rotations from the first step on the regular 15-second heartbeat, retrying if ESPHome is not ready. Preserve the user's state on HA shutdown or integration unload.
- Persist explicit stops, manual scene overrides and changed playlists; expose `rotation_pending` while waiting to restore. Older installations start off until enabled once.
- Add restart, retry, cancellation, invalid-playlist and persistence regression tests. No firmware update required. Beta 8 restart restoration and manual off persistence confirmed by the tester; delayed connection and multi-device behavior remain separate acceptance checks.
- Beta 7 navigation and glitch-free rotation transitions confirmed by the tester on physical hardware.

## 0.4.0 beta 7 — Navigation and rotation transitions

- Separate Scenes and Rotation into top-level designer views, with independent saves, retained unsaved scene drafts and guarded rotation navigation.
- Prepare all five widget payloads in HA and commit them with a single new firmware action, validated against a copy of the widget state. Older firmware falls back to sequential updates.
- Add a five-second bounded firmware handoff margin while retaining the configured HA step timer, preventing premature expiry during normal transitions. Five physical panels still redraw serially.
- Beta 6 rotation ran on hardware but exposed mixed-scene frames and a brief unintended clock flash. Beta 7 navigation and glitch-free transitions confirmed on physical hardware; both companion and firmware were updated.

## 0.4.0 beta 6 — Per-device rotation editor

- Configure individual device playlists from the designer: choose a device, add/remove/reorder clock or shared scene steps, set durations and save independently of scene drafts.
- Reuse existing rotation validation and config-entry options. Check catalog and playlist revisions before saving; refresh only the selected loaded dispatcher. Existing native options and HA rotation switch remain available.
- Beta 5 scene deletion confirmed by the tester. Beta 6 practical validation pending; no firmware or scene-schema changes.

## 0.4.0 beta 5 — Shared scene deletion

- Delete saved scenes directly in the designer with an explicit confirmation, stale-revision protection and last-scene protection. Reuse shared catalog persistence and existing device/rotation handling.
- Beta 4 graph preview and Auto scale layout confirmed by the tester. Beta 5 deletion confirmed by the tester; no firmware or scene-schema changes.

## 0.4.0 beta 4 — Recorder graph preview

- Load bounded Recorder history for draft graph widgets using the device dispatcher’s existing query and sampling logic. Cache by entity and selected window, deduplicate queries, and fall back to live browser samples when unavailable.
- Show the graph data source and align the Auto scale checkbox with its label and explanation.
- Firmware-matched beta 3 preview confirmed against physical displays, except for the previously browser-only graph history. All 47 Python tests, JavaScript syntax, preview and color tests passed for beta 3. Beta 4 practical validation confirmed by the tester; no firmware or scene-schema changes.

## 0.4.0 beta 3 — Firmware-matched pixel preview

- Render the firmware's 54-glyph 5×7 font, circle-safe text layout, gauge positions, integer lines, progress bars, and RGB565 colors on a 240 × 240 logical canvas. Pixelated round display scaling replaces browser font rendering.
- Preview at full brightness; missing data displays NO DATA. Graphs use browser samples with the firmware's normalization and sensor fallback before enough samples exist. Recorder preview remains pending.
- Add source-parity checks for glyphs, bands and gauge positions and unit tests for representative raster operations. No firmware or scene-schema changes. Practical browser/hardware comparison confirmed for layout, except for graph history.
- Device Builder OTA with automatic Nixie assets confirmed on the physical device.

## Unreleased — Automatic Nixie artwork build

- Generate all 36 Nixie glyphs during ESPHome code generation using Pillow and a bundled dependency-free raw LZ4 encoder; retain the 160-to-240-pixel tiled renderer and face indices.
- Fetch original Info Orbs images from pinned upstream blobs, verify hashes and cache locally. Track the two generated OrbDeck PNG source sets (committed in `ad4232e`). Do not redistribute original JPEGs or their generated arrays.
- Default Device Builder core selects automatic artwork; the local CLI wrapper preserves procedural CI and custom-header overrides. No new runtime or manually installed Python dependencies.
- Pure encoder tested against the native LZ4 decoder on synthetic blocks and all 24 generated PNGs: 537,966 packed bytes including palettes/offsets, versus 532,865 with the former high-compression encoder. Device Builder compilation and graphics on the physical device were confirmed with `ad4232e`. OTA confirmed; exact flash usage and individual face checks remain unreported.
- Shared scene creation, color wheel and persistence through HA restart confirmed on beta 1; legacy import not tested because the old entry had already been deleted.

## 0.4.0 beta 2 — Scene header layout

- Place scene selection and scene name in the same row, aligned at the top, with a single-column mobile layout.
- Remove the redundant shared-library banner. No scene storage or firmware changes.
- Browser validation pending.

## 0.4.0 beta 1 — Shared scene library

- Store scenes globally in versioned HA storage instead of per device; editor no longer selects a device.
- Import legacy entries once, retaining original options, deduplicating identical layouts and preserving conflicting layouts with unique names/IDs.
- Keep device selections and rotations independent, mapping legacy scene references; refresh loaded dispatchers after shared edits without recreating entities.
- Native scene options and visual editor use one catalog and optimistic revision checks. No firmware changes.
- Back up HA before migration. Migration, unit tests and practical validation pending; removed entries require backup recovery.

## Unreleased — Separate device credentials from shared firmware

- Extract the common OrbDeck firmware into `firmware/orbdeck-core.yaml` without secret references; keep device-specific identity, Wi-Fi, API key and OTA password in the local YAML.
- Device Builder retains its normal wizard-generated configuration and adds the common package. No mandatory extra global API/OTA secrets.
- Keep the original CLI entry point as a local package wrapper, preserving existing secret names and artwork overrides.
- No hardware or rendering changes. Device Builder compilation and reflashing an existing ESP32 with new local credentials confirmed by the tester. A subsequent OTA update, artwork-enabled build and the refactored CLI route remain unverified. The released v0.3.0 tag is unchanged.
- Document the per-entry scene storage limitation exposed by renaming the ESPHome device, and prioritize lossless migration to a shared HA-side catalog.

## Unreleased — Device Builder first-installation guide

- Make blank-ESP32 USB installation the primary Device Builder example; no existing firmware, static IP or generated artwork required for the procedural build.
- Separate the existing-device migration example and preserve its optional local artwork header.
- Clarify that complete factory builds and fresh-install artwork packaging still need validation. Version 0.3.0 has been published; no firmware or companion code changed here.

## 0.3.0 — Visual Scene Editor

Release candidate prepared from beta 6. Includes the native HA light color wheel, visual editor, device registration, RGB widget protocol and configurable empty slots. The tester confirmed the final color wheel works. Final unit-test rerun and a full regression pass are still required before publication; do not infer validation of every RGB/empty-display case from the color-wheel confirmation.

The Device Builder guide now describes migrating existing photographic builds using the existing generated header, keeping all local artwork out of Git. The example is pinned to the intended v0.3.0 tag. Device Builder compilation and migration remain untested.

## 0.3.0 beta 6 — In-editor color wheel

- Replace the operating-system RGB dialog in the visual editor with HA's native light hue/saturation wheel in a local modal.
- Add brightness adjustment, exact HEX, quick colors and live draft preview with Apply/Cancel.
- Apply to base, threshold and status colors; no light entity or device service calls.
- Fall back to HEX and presets if HA's lazy wheel module is unavailable. Native options retain their standard selector.
- No firmware or scene-schema changes. Practical validation pending.

## 0.3.0 beta 5 — RGB colors and empty displays

- Align scene actions and the numeric-only toggle in the editor.
- Native HA RGB color picker in visual and native configuration, including threshold and status rules.
- Extend firmware color arguments to accept #RRGGBB and add per-slot disabled display options: black, NO DATA, DISABLED or custom text.
- Preserve older scene configurations and support legacy firmware with nearest named color / NO DATA fallback.
- Beta 4 visual editor rendering, native entity selection and saving confirmed. Beta 5 passed 41 companion tests, JavaScript syntax validation and the host widget test before the reserved action parameter fix. Rename the ESPHome API parameter `text` to `empty_text` on both sides; firmware validation and practical testing remain pending.

## 0.3.0 beta 4 — Visual editor UI polish

- Separate scene and orb configuration, improve labels, spacing, preview selection and rule layout.
- Native HA entity selector with optional numeric filtering and explicit fallback; reject incomplete entity IDs on save.
- Automatic entity units, grouped metric/imperial presets and custom display text; no numeric conversion.
- Five single-choice decimal buttons, clear preview empty states and a local monochrome OrbDeck sidebar icon.
- Preserve the existing scene schema and firmware. Beta 3 device registration and editor rendering confirmed; beta 4 practical validation pending.

## 0.3.0 beta 3 — Device registry compatibility

- Register a stable OrbDeck-owned device for all five companion entities, independent of ESPHome discovery timing.
- Resolve the native device in its own config-entry scope and link via its device ID instead of attempting cross-entry device ownership. Preserve entity unique IDs and saved scenes.
- Device registry behavior verified against HA 2026.11.0 source; practical validation pending.

## 0.3.0 beta 2 — Editor fixes and physical device association

- Avoid the reserved HTML slot property in the custom-element constructor; restore native configuration dialogs by removing the global config-panel redirect.
- Attach existing companion entities to the verified ESPHome device MAC; classify the integration as a device, preserving entity unique IDs and configuration.
- Add an experimental ESPHome Device Builder remote-package example and instructions (procedural clock only).
- Runtime retesting and Device Builder validation/compilation pending.

## 0.3.0 beta 1 — Visual scene editor

- Local admin-only OrbDeck sidebar panel with five clickable live previews.
- Edit existing scenes, create and duplicate layouts, and configure widget settings and rules.
- Server-side validation and configuration revision check; native options remain available.
- Approximate browser text and live-only graph previews; no firmware change.
- Comprehensive README user guide and a contributor rule to keep documentation synchronized with every user-visible change.
- All 36 companion unit tests and the JavaScript syntax check passed for beta 1. Practical UI validation pending.

## 0.2.0 — Scenes & Rotation

- Named widget scenes: create, edit, duplicate and delete up to 20 five-orb layouts.
- Home Assistant select entity for scene activation and automation.
- Existing single-layout configuration is retained as Default.
- Restore the selected layout without automatically activating the display override.
- Add the existing OrbDeck wordmark to the README.
- Ordered scene rotation with individual durations, repeated entries, base-clock steps and a runtime HA switch.
- Finite firmware timeouts protect the clock if HA stops; manual controls cancel rotation.
- No firmware changes.

Named scene management passed all nine practical checks on one installation and all 28 companion unit tests before the rotation changes. Rotation was confirmed on one physical installation and all 33 companion unit tests passed.

# 0.1.7 — First versioned companion preview

## Installation

- Requires Home Assistant 2026.11.0 or later and the current OrbDeck widget firmware.
- Update the OrbDeck integration in Marketplace, then restart Home Assistant Core.
- Existing widget configuration and rules are retained. No ESP32 reflash is needed if the current widget firmware is already installed.

## Highlights

- Event-driven widget updates: changes are coalesced for 500 ms and only affected slots are updated. A 15-second heartbeat preserves the 60-second widget TTL.
- Five configurable widget types: sensor, gauge, progress, status and graph.
- Recorder-backed history with selectable 15-minute to 24-hour windows, optional automatic scaling and a live RAM fallback.
- A single configuration form with five expandable orb sections, type-dependent settings, and zero to ten numeric color thresholds or status mappings per orb.
- Configurable zero to four decimal places, bounded text and circle-aware rendering.
- Marketplace installation, native ESPHome actions, and local-first operation.
- Clock and temporary notifications remain independent of the companion.

## Validation and limitations

All five widget types, live updates, dynamic rules, the single-page configuration, decimal selection, and near-real-time event delivery have been exercised on one physical installation. Configuration persistence and reconnect after a Home Assistant restart were also confirmed. Recorder source logs have not been independently checked.

This is an experimental preview, not a production-stability claim. Named scenes, scene rotation, a graphical live-preview editor and broader compatibility testing are future work. The original Nixie assets are not redistributed; the firmware development guide explains local asset preparation.

See [the setup guide](https://github.com/LeDomme/OrbDeck/blob/main/docs/home-assistant.md) for details.
