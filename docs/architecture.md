# Architecture (clock and initial scene layers implemented)

## Layers

1. ESPHome/ESP-IDF: GPIO, SPI, WLAN, encrypted API, authenticated OTA, SNTP and preferences.
2. Hardware profile: fixed original pinout, one reset pulse, independent active-low chip selects, serialized drawing.
3. Renderer: native mipi_spi initially, 12.5% RGB565 buffer per screen (~70.3 KiB total pixel storage, excluding other allocations). Benchmark memory, SPI bandwidth and redraw times; switch to a shared tiled buffer external component only if necessary. No LVGL in the baseline.
4. Scene engine: five independent slots or one coordinated five-orb scene, typed widget configs and dirty-state rendering. Native display lambdas may be invoked multiple times per update: no side effects.
5. Control/state: one source of truth for physical buttons, HA entities and API actions. Publish state changes in both directions. Local controls continue without HA.
6. Integration: HA supplies values or pushes typed widget data through bounded API actions. Dynamically selecting an arbitrary HA entity at runtime requires a HA-side dispatcher or equivalent integration, not merely an ESPHome YAML substitution.

## Scene resolution

Historical initial preview (superseded by the beta 6 unified notification architecture below): persistent Clock Face < one automation face override < one temporary text notification. Each transient layer is replaceable independently; durations use unsigned monotonic elapsed time and expire even when hidden. Overrides support zero duration (until cleared), notifications always expire. Both layers are volatile and cleared on reboot. The base selection remains separate from the effective face. Multiple simultaneous overrides, IDs and arbitrary priorities are future work.

## Clock

The clock preview uses a procedural Nixie-style fallback and a seven-segment digital face. Two project-generated Nixie styles share one tiled rendering pipeline. Beta 13 removed the original Info Orbs artwork to reduce flash use; beta 15 removes the legacy face 0 from selection. The remaining render IDs are unchanged. Beta 9 adds a procedural beveled clock, renamed Digital Glow in beta 10 without altering its renderer or saved index. Beta 10 appends a separate VFD face with tapered, slanted electrode geometry, split center bars, inactive diagonal/center electrodes and layered phosphor colors. Fixed integer scanlines fill the polygons as a procedural fallback. Beta 11 replaces normal VFD digits and the 24-hour colon with borderless PNG artwork using the same tiled pipeline as Nixie, while preserving the fallback for special glyphs and 12-hour center panels. Base clock selection maps persisted select indices to render face IDs, preserving the reserved notification and widget faces. The experimental beta 12 VFD Matrix was removed in beta 14 following hardware appearance review. Beta 14 preserved remaining face IDs and select indices. Beta 15 compacts the visible list and uses a versioned entity preference for stable render IDs, migrating the earlier stored index once; unknown or removed faces fall back to Nixie. Beta 16 adds Retro LED using twelve red seven-segment PNGs and the shared tiled renderer. Its new render ID 10 does not reuse the retired matrix ID 9. Other retro hi-fi meter faces remain planned. Prefer procedural rendering where practical to preserve application flash. An initial five-slot Widgets override accepts bounded text, value, unit, accent color and optional progress independently per panel. Data is volatile, with monotonic per-slot expiry and stale/empty display states. Identical pushes renew TTL without redraw. Procedural gauge, progress, status and graph styles share the pixel font and slot state. Graph data is supplied by HA as up to 32 normalized points; no local history database. Additional custom faces remain planned. Use SNTP and native API time synchronization as independent inputs to the same system clock, with a shared explicit configurable timezone; when never synchronized, show an explicit unsynced state rather than invented time. No battery-backed RTC is assumed. Refresh only changed digits/colon, not all five orbs each second. Software brightness is not physical backlight control.

## Scheduled brightness (beta 17)

The ESP32 evaluates a pure local-time interval helper in the existing 250 ms render path, using the same clock as the display. Start is inclusive, end exclusive; equal or invalid times and unsynchronized clocks disable the interval. Effective brightness is the minimum of the persisted normal setting (10–100%) and night limit (1–100%) while active, otherwise normal brightness. All scene layers share this value; existing dirty checks redraw only when effective output changes. Native template switch, time and number entities persist only configuration, not transitions. Diagnostic entities publish only on change. No new framebuffer, scheduled flash writes or HA runtime dependency.

## Display diagnostics (beta 21)

Stable render ID 2 remains reserved for Test Pattern, but is no longer a base face. Clock preferences keep their existing versioned stable-ID key. Previously saved ID 2 and removed/invalid legacy selections fall back to Nixie; the pre-beta-15 index mapping is explicit and independent of the current menu. The native diagnostic Display Test button activates a 30-second volatile override. The existing API name Test Pattern and effective-scene reporting remain compatible. This deliberately reuses the one override slot; it does not add a scene layer or resurrect the replaced override. Notifications retain priority.

## Configurable colon (beta 20)

One persistent native select stores the global colon mode (append-only indices 0–2). The pure helper in `clock_colon.h` maps valid time to the existing lit/dim artwork glyphs or a distinct hidden glyph. Hidden is outside the artwork range and is not the legacy blank-digit glyph; the tiled artwork renderer therefore leaves that slot for the procedural renderer, which skips the colon dots but preserves supported AM/PM. Invalid time retains the existing dim colon unless Off is selected. Test Pattern and transient scene layers are unchanged. Existing glyph-based dirty detection handles transitions without forcing digit redraws; Steady and Off eliminate second-driven center updates. No new artwork, buffer or hardware configuration.

## Clock colors (beta 19)

Two native RGB light states expose the HA color wheel and persistent color/enable settings; their channels share a no-op software output, never a GPIO. The render pass reads the effective face's target RGB values (including the light's intensity) and stores an RGB24 value or the out-of-range original-palette sentinel in the render snapshot. Dirty detection includes that value; only the active face triggers color redraws. The default palettes are byte-for-byte unchanged. Custom Digital Glow derives its halo, glow and inactive bars from the selected core color with fixed integer scaling. Existing brightness/night scaling is applied after palette selection. No new artwork or framebuffer. Firmware flash cost of the native light subsystem must be measured before accepting the feature.

## Configurable physical controls (beta 18)

Three debounced GPIO inputs keep their original binary sensor identities. A small volatile state machine records press time, rejects unarmed releases and classifies at 800 ms using unsigned elapsed time. The configured short or long action runs once on release. Six native persistent template selects share an append-only action index mapping. A single validated dispatcher handles GPIO and the remote `press_configured_button` action. It changes existing entities through their native calls, preserving settings and publication behavior, and uses the existing renderer for redraw. No new framebuffer, polling loop, press-event flash writes or HA dependency. Only changes to persistent settings use normal ESPHome preferences. Clearing local overrides does not stop HA's independently managed rotation.

## Planned HA surface

- Select: base scene, clock face, time format.
- Numbers: software brightness, cycle interval; switch: auto cycle (night mode implemented in beta 17); buttons: next, previous, redraw.
- Read-only effective scene and connection/health state.
- Implemented API actions: set_scene_override, clear_scene_override, show_notification, dismiss_notification; see development.md for arguments. Implemented widget actions: set_widget, set_widget_style, set_graph_widget and clear_widget. Future API: multiple identified override layers and richer widget types.
- No arbitrary remote code execution. Bound string lengths, widget counts, update frequencies and durations.

## Runtime configuration

Start with compiled templates; gradually expose a bounded, versioned scene configuration with persisted settings, without reflashing. A runtime editor or HA-side UI is a later milestone, not a requirement for hardware bring-up. Do not promise unlimited graphics storage on 4 MB flash.

## Home Assistant companion preview

The custom integration discovers available OrbDeck action prefixes through the existing ESPHome service registry. A shared HA catalog stores up to 100 named five-slot layouts (legacy imports are never truncated); each config entry delivers current values on state changes and through a periodic heartbeat via the native API actions. Explicit buttons activate or clear the Widgets override. The ESP32 remains independent of the companion for clock and notifications. Recorder-backed graphs query the selected time window in the Recorder executor, cache the result, and resample to at most 32 normalized points. Live RAM samples remain a fallback. Text is fitted to circle-aware bands to avoid the outer ring and gauge dots. Optional threshold colors and up to ten status mappings or thresholds per widget are resolved on HA before dispatch and preserve the firmware API. Only configured entities are subscribed; event bursts are coalesced for 0.5 seconds, unchanged event payloads are suppressed, and a 15-second full refresh renews TTL. A single lock serializes writes; event updates use cached graph history without querying Recorder. The companion selects one named layout at a time; switching layouts resets subscriptions, graph history and dispatch state under the existing lock. Restoring a saved selection does not override the clock. An ordered HA-side playlist schedules finite-duration widget overrides or clears the override for base-clock steps. Beta 8 persists the rotation enable preference in HA config-entry options only when it changes. Step position, timer and transient notifications remain volatile. The dispatcher resumes enabled rotations at the first step via its heartbeat after startup, retries pending restoration failures, and leaves explicitly disabled rotations off. Manual controls cancel rotation persistently and firmware timeouts prevent an orphaned permanent override. Notifications retain higher priority and do not pause rotation.

The options editor uses native Home Assistant 2026.11 expandable sections and conditional field visibility, with multiple-object selectors for adding/editing/deleting style rules. All five slots are saved atomically in the shared catalog; no custom frontend is required.

The visual editor is an optional admin-only local custom panel with authenticated WebSocket commands. Only its static frontend directory is exposed. It edits the shared HA catalog using server-side slot validation and an optimistic revision check; saving updates loaded dispatchers. Preview rendering is browser-local and never writes to the device before saving. Beta 5 adds an admin-only scene deletion command with optimistic revision and last-scene checks, using the existing catalog replacement and device notification path. Beta 6 adds independent per-device rotation read/write commands with catalog and playlist revision checks, existing rotation validation and a targeted dispatcher refresh; rotation remains stored in each config entry. Beta 7 separates views and introduces a single bounded five-slot firmware scene action; all slot data is validated before state replacement and redraw, with a five-second finite override handoff margin.

HA 2026.11 scopes device identities to their owning config entry. The companion owns one device per action prefix and associates its entities with that device using a stable identifier. A verified native ESPHome device is linked via its scoped device registry ID; discovery is not required for creating the companion device. No cross-entry device merge is attempted.

Extended widgets use the existing bounded slot storage: RGB accepts a validated six-digit hex argument and EMPTY adds a renderer kind with a bounded message (or black). No extra framebuffers or persistent firmware storage. The new empty-widget action is the capability marker; older firmware receives legacy color names and clear actions. Empty-mode state is renewed by the HA heartbeat and expires safely.

Device configurations own the device name, Wi-Fi credentials, API encryption key and OTA password. The common `orbdeck-core.yaml` package contains only shared firmware definitions and no `!secret` references. Device Builder imports it remotely; the standalone CLI wrapper imports the same file locally. Hardware settings and action names remain unchanged.

The shared catalog beta stores scene definitions in versioned HA storage (`orbdeck.scene_catalog`), imports legacy entries exactly once with ID mappings, and keeps original scene options for recovery. Rotation remains per entry; old IDs are mapped when interpreting archived playlists. All writes serialize under a catalog lock and check a revision. The editor and native forms use the same catalog. Loaded dispatchers replace their scene snapshots and refresh changed active layouts without recreating entities.

Automatic artwork is a build-only external component imported from the same package checkout. The beta 16 default core configuration generates all 48 glyphs using Pillow and a bounded raw LZ4 tile encoder, retaining the existing C++ decoder and renderer. Only the repository PNG sets are used; no upstream image download is required. No external runtime service is added. CLI builds can retain their procedural baseline or select a custom header.

The beta 3 designer implements the firmware widget raster in integer canvas coordinates, reusing the 54 bitmap glyph patterns, text bands and gauge coordinates derived from the C++ source. A source-parity test guards these tables. It quantizes colors to RGB565, clips the 240 × 240 canvas to a round panel, and uses the same graph normalization and sensor fallback. Beta 4 shares the dispatcher’s Recorder history helper via an admin-only WebSocket endpoint; requests are bounded to supported windows, cached by entity/window in the browser, and limited to five in flight per panel. Live fallback and physical display response remain distinct; no device writes occur during preview.


## Current weather (0.5.0 beta 3)

Weather uses the existing slot fields, with WidgetKind::WEATHER appended and progress restricted to stable condition IDs 0–14. The native set_weather_widget action indicates support; older firmware receives a sensor widget. HA formats temperature and unit from current weather state attributes, applies existing numeric color rules, and uses the condition name as a default label. The browser mirrors the integer icon geometry and text bands. No new framebuffer, image assets, credentials or direct provider polling. Forecast data is a separate next task.

Beta 4 moves the weather unit text band six logical pixels lower in both renderers; circle-aware fitting and all other geometry are unchanged.

Beta 5 adds a HA-side forecast period setting and a bounded shared cache of up to three local calendar dates per weather source. HA supplies the forecast condition/temperature through the unchanged current-weather slot payload and its atomic scene variant; the editor reads the same cache via an admin-only WebSocket command. No firmware or layout changes.


## Date (0.5.0 beta 6)

A companion-only Date slot sends the existing sensor kind, with bounded weekday label, DD.MM. value and year unit. HA computes the local date from its configured timezone during refresh, and the browser uses the HA timezone for the preview. Weekday language can follow HA (German or English fallback) or be explicit. No new firmware entities, state storage or framebuffer. Date slots need no entity subscriptions; TTL and atomic scene behavior are unchanged.


## Calendar (0.5.0 beta 7)

A companion-only Calendar slot subscribes to a calendar entity and reads the single current/next event attributes. Bounded title (or fixed label), local start time/date and all-day indicator use the existing sensor kind and atomic scene contract. Offset-aware timed starts are converted to HA timezone; local/all-day dates remain unshifted. Missing or malformed data is cleared or shown as NO DATA. No new firmware state or polling API. The browser mirrors the same formatting; source calendar limitations remain.

Beta 8 adds a single-cell U+2026 ellipsis to the shared bitmap font and the bounded UTF-8 decoder. Calendar titles use it when longer than ten normalized glyphs; the new calendar action advertises glyph support and uses the existing sensor payload. Older firmware receives ASCII dots instead, including atomic scenes. The existing optional label remains the custom title; no schema migration is necessary. The preview mirrors the updated font. The historical 54-glyph font is extended to 55 glyphs.


## Optional sensor symbols (0.5.0 beta 9)

The companion stores an optional stable symbol name for Sensor slots. Firmware ICON kind uses progress as a bounded ID 1–12; set_icon_widget is the capability marker and uses the existing styled payload. Atomic scenes use the same schema; older firmware receives an ordinary sensor update. Twelve original monochrome 16x16 row masks use the selected accent and render at 4x scale with the weather text bands. The editor mirrors the bitmap masks; None preserves the original sensor layout. No new per-slot storage or image dependencies.


## Large value (0.5.0 beta 10)

LARGE extends the existing widget enum and styled/atomic scene payload, requires progress -1 and reuses bounded slot storage. A dedicated set_large_widget action advertises support. Fresh values use wider circle-aware bands, accent color and optional muted unit, without title; old firmware falls back to SENSOR. The humidity and water bitmap masks are replaced without changing stable IDs. The designer retains selection when reopening the saved scene and resets it when opening another scene. No new framebuffer or per-slot storage.

Beta 11 replaces only the Water bitmap with the centered humidity droplet, omitting the percent sign. Stable icon IDs, storage and rendering geometry remain unchanged; firmware and editor use identical masks.

Beta 12 tightens shared option validation and improves designer save-error navigation without changing the persisted schema or firmware. Mixed-scene tests cover the new widget kinds and existing sensor contract.

Beta 13 keeps scene-save feedback as transient frontend state and mirrors it beside the save controls. An orb-specific error marks its preview and selected settings panel. No persistence or firmware changes.

## Portable scene files (0.6.0 beta 1)

Versioned single-scene JSON contains only the name and five normalized editor-form slots. The admin-only import command validates size, format, fields and the existing slot contract against the current catalog revision, producing an unsaved draft with a collision-free name and no persistent ID. The normal save path allocates a fresh ID under optimistic revision checking; catalog replacement remains atomic. The format is not a full HA backup and never restores device rotation settings. No firmware protocol changes.

## Spanning progress (0.6.0 beta 2)

Five identical normalized slot configurations represent a coordinated scene without changing catalog schema or IDs. HA maps total percentage to five segment percentages, keeps outer payloads stable when their segment is unchanged, and puts the total percentage on panel 3. SPAN_PROGRESS appends a firmware kind, reuses progress and bounded text fields and the existing atomic scene contract, and draws one 220x40 bar inside each round panel. Capability detection uses set_span_progress_widget; older firmware receives five normal progress widgets. The designer mirrors the geometry, synchronizes the draft and validates identical configs on save/import. No new framebuffer; ordinary event delivery remains serialized, not simultaneous.

## Multi-Orb Text / Value (0.6.0 beta 3)

The companion adds span_text and span_value scene kinds while preserving the original span_progress kind and firmware actions. All five normalized configs must match. Text with an empty entity ID uses the label field as static content; entity text uses its state. HA snapshots the source once per refresh, converts to five padded glyphs, then dispatches one existing Large value per nonblank cell and an existing empty action for blank cells. Numeric text uses fixed formatting with reduced precision and an explicit OVFL marker; no significant digits are sliced. A missing source displays NO DATA in the center. The existing atomic rotation contract and catalog/export schema are unchanged. No firmware code or partition changes.

## Multi-Orb Text marquee (0.6.0 beta 4)

Append a volatile MARQUEE widget kind using the existing 32-byte graph sample buffer for decoded glyphs. A shared monotonic phase is established by the first slot on changed content, not on heartbeat. During existing 250 ms render passes, derive Large/Empty render snapshots from that phase (500 ms per glyph, three-space gap); dirty detection compares visible glyph and kind as well as revision. No animation network traffic, persistent device state or extra framebuffer. The existing atomic scene payload transports the complete bounded text, with a new per-slot capability action; older firmware retains the five-character fallback. Sequential event updates are not simultaneous. The browser has a separate local preview timer; its phase need not match hardware. Extended physical validation pending.

## Multi-Orb Graph (0.6.0 beta 5)

The companion stores five identical span_graph configs under the existing catalog schema. Slot 1 owns the shared 32-point Recorder cache and live history; snapshot the HA source once per refresh for consistent values and colors across all five panels. Normalize once over the entire time range, interpolate to 31 integer points, and send five seven-point segments sharing endpoints. The firmware appends SPAN_GRAPH using the existing graph buffer and bounded sample validation; draw a line segment in a circle-safe 204x82 region, with current value/label/unit on panel 3 only. The existing atomic scene transport carries the five segments. Capability detection uses set_span_graph_widget; older firmware shows the ordinary center graph and blank outer panels. No extra framebuffer, persistent state or graph storage. Browser uses the same resampling and raster geometry; separately refreshed history can differ. The physical display gaps are unavoidable. Host and physical validation pending.

## Unified notifications (0.6.0 beta 6)

The HA companion is the only notification arbiter: a bounded per-device in-memory queue of 16 IDs with stable scene references, explicit priority, monotonic expiry and newest-wins tie breaking. One native action handles text and saved scenes; no designer configuration or legacy wrapper. The active winner is rendered into an independent volatile WidgetState bank via the existing atomic five-slot payload, with a unique presentation token and maximum 30-second renewable lease. Text reuses the Multi-Orb Text formatter, large glyph and local marquee; scene notifications have a separate render context/history and do not modify the regular dispatcher selection, subscriptions, rotation or firmware widget bank. Live notification data refreshes on the 15-second heartbeat; expiry is scheduled independently. No persistent notification queue or shared framebuffer. Physical dismissal suppresses only the current token locally; a new token can present again. HA restart clears the queue, device restart discards the presentation, and an active HA queue may re-present its winner after reconnection. No notification-specific event subscription in this beta. Firmware, UI and physical acceptance pending.

## Single-orb Text widget (0.6.0 beta 7)

Append TEXT as a widget kind; store up to 32 decoded glyphs in the existing samples buffer and retain ordinary TTL/revision semantics. The pure renderer uses a bounded four-line integer word-wrap layout and tests full glyph rectangles against the same 105-pixel safe circle as existing text. No dynamic allocation, new artwork or framebuffer. HA normalizes and truncates entity text, handles unavailable states and sends the existing styled payload with a new set_text_widget capability action; atomic scenes and scene notifications use the same kind/value fields. Old firmware receives shortened Large/Sensor payload. Browser mirrors layout and font. Notification scene selector now uses standard dropdown mode, retaining stable IDs; native HA verification pending.

## Reusable API sources (0.6.0 beta 8)

Independent of widget configuration, a global HA-side SourceRegistry persists bounded endpoint definitions/field IDs using private atomic Store. The sensor platform loads once at integration setup, not per device; one native SensorEntity per field has an integration-scoped stable unique ID. A single 15-second scheduler polls due sources using monotonic time and at most four concurrent requests, one response per source, with an identity check before publishing so removed or edited sources cannot publish stale results. JSON scalar paths use dotted keys and bounded array indices; plain text uses the root. Invalid/missing fields or fetch failures mark sensors unavailable. Existing HA state subscriptions, Recorder, scene export and firmware transport are unchanged. Admin-only WebSocket commands expose redacted definitions, bounded path/type discovery and selected values; optional HTTPS headers never load back into the editor and cannot be retained across an origin change. HTTP transport validates actual DNS results, public literal IPs, standard ports, no redirects/proxy/cookies, 10-second total timeout and 256 KiB identity-encoded body. Private storage is not encrypted. Never expose sensitive upstream fields as normal HA sensors. No firmware changes; native HA setup, sensor lifecycle and UI validation pending.

## Consistent editor design (0.6.0 beta 9)

The local frontend shares editorPanel, editorActions and renderFeedback helpers across scenes, current per-device rotations and API sources. The API source draft is distinct from the saved sensor snapshot; collapsible per-field editing and advanced header controls do not change backend storage or transport. Duplicate drafts copy only non-secret editable field configuration, omit field IDs and use clear header mode. Test responses are invalidated on draft edits; saved sensor values are labeled as such. Existing admin-only commands, revision checks, notification/rotation state and firmware are unchanged. The shared named rotation model is intentionally deferred to beta 10.

## Rotation activation recovery (0.6.1)

An optional per-entry rotation epoch is persisted atomically with changes to the effective playlist in the shared catalog. A saved enable intent is valid only for its matching epoch. Existing catalogs and entry options without epochs use zero, preserving legacy enabled rotations on ordinary restart. Each effective change increments the affected entry's epoch, even if a later edit restores the old steps. Renames and unchanged effective playlists do not invalidate intent. Dispatchers use the epoch belonging to their local playlist snapshot, not a newer catalog value during an in-flight start. No new firmware state or periodic storage writes.

## Shared rotation library (0.6.0 beta 10)

The shared scene catalog also stores named rotation definitions and per-entry assignment IDs, including explicit null migration markers. One-time migration uses the existing legacy scene mapping and normalized ordered steps, deduplicates exact matches and leaves original options and enabled preferences in place. Shared catalog writes are atomic and revision-checked under one lock; scene deletion prunes rotation references in the same store write. Assigned definitions cannot be deleted while referenced by existing entries. Dispatchers still own independent step timers and per-entry enable options; effective playlist changes stop only affected devices and clear reachable running overrides. Native Rotation selects expose names and store IDs through the shared catalog; renames do not change playback. Notification and firmware transport are unchanged. Real HA validation pending.

## Analog clock and designer separation (0.6.0 beta 11)

Append Analog as stable render face 11, preserving all other base IDs and legacy migration. ClockFrame carries seconds-of-day only for Analog; its center slot is dirty once per changed second while outer glyphs use ordinary dirty detection. Use an integer quarter-wave sine table with half-degree interpolation, bounded tick/hand coordinates and existing display primitives. No extra artwork, heap allocations or framebuffer. The existing clock source, brightness, night mode and scene layers remain authoritative. The sidebar panel becomes OrbDeck Designer, with playlist management but no device assignment mutation; native HA Rotation select and Scene rotation switch own device controls. Existing catalog assignment IDs and deletion guard remain. Firmware and HA UI verification pending.

## Independent analog clock widgets (0.6.0 beta 12)

Supersede the beta 11 hybrid base face (retire ID 11). Append ANALOG to WidgetKind. The existing styled payload stores signed UTC offset seconds in value, optional label and color, progress 0/1 for seconds hand, empty unit and zero graph points. The existing atomic scene path works for both normal and notification banks. ClockFrame stores UTC seconds-of-day; pure analog_slot_time applies offset and optional minute quantization, used for drawing and dirty comparison. No per-slot growth or persistent clock widget state; stale TTL suppresses the dial. HA handles IANA timezone validation and DST refresh with zoneinfo; ESP32 has no timezone database or new network dependency. Browser preview uses Intl time-zone data and the same integer geometry. Preserve old base IDs and scene-file import for pre-beta-12 forms. Full physical validation pending.

## Calendar views and explicit scene activation (0.6.0 beta 13)

Calendar.get_events requests are shared per entity/local date/timezone in a 32-entry LRU-like cache, up to five concurrent fetches, five-minute successful TTL and one-minute failure TTL, four-second timeout. Normalize at most 256 events to bounded title/start/end, compare timestamps across DST; period overlap uses exclusive end. Agenda keeps two ongoing/upcoming entries and a saturated overflow indicator, encoded as 32 glyphs in the existing samples buffer through a styled kind; Month uses label month/year, value day/month-length, progress first weekday and unit ISO week/language. Both append WidgetKind values and use the existing atomic scene transport and notification bank. No per-slot growth or artwork. Countdown and count use sensor payloads; preview uses the same server formatting for extended Calendar views and mirrors month geometry locally. Native Activate scene acquires the dispatcher lock and reuses explicit activation, without dismissing notifications. Prior scene-file schemas are accepted for backward import. Full physical validation pending.

## Month grid readability (0.6.0 beta 14)

Month-day glyphs use a dedicated small 3×5 row-mask table, scaled by integer 2×3 pixel rectangles; the existing 7-column/6-row cell geometry is unchanged. The pure month_cell helper and host bounds tests cover every possible 31-day arrangement, and the frontend parity test guards the digit table. No image asset, new data field or persistent storage.


## Portable configuration bundles (v1.0.0 development, #19)

The private atomic scene catalog is now the sole durable source for scenes, rotations, device assignments, rotation epochs and API source definitions. SourceRegistry validates and migrates its old private store exactly once under the catalog lock, retaining the old file as an archived recovery snapshot. The presence of the new source key is the migration marker (including an empty dictionary). API source saves and catalog writes share one lock. A configuration merge uses one verified atomic catalog write; only after read-back verification does the source registry refresh sensors and the catalog notify device dispatchers. Uncertain write outcomes block further writes until a restart reads the durable state; runtime side effects are not independently persisted as part of the backup. Existing rotation epochs still invalidate changed effective playlists atomically.

The admin-only version-1 JSON format `orbdeck.configuration` uses explicit field allowlists, duplicate-key rejection, existing widget/source/rotation validation, 2 MiB document and collection limits, and stable scene, rotation and source IDs. The import planner is pure and deterministic: identical IDs/definitions are reused, conflicting IDs/names remapped into non-destructive copies, rotation references rewritten, external entity IDs and destination device assignments explicitly reviewed. Stable API field IDs are kept where possible; new sensors receive collision-checked field-ID-based entity ID suggestions, with existing HA registry identities taking precedence. A preview token binds the document, mappings, catalog/source revisions and resulting preview; apply recomputes under the shared lock and requires explicit confirmation. No HTTP request or persistent write occurs during preview. Header values and runtime state are excluded; new protected sources retain a credential-required marker and remain unpolled until the administrator configures or explicitly clears headers. Existing exact-match sources keep destination credentials. Single-scene file support remains unchanged.

Host regressions cover migration, collisions, round-trip, stale previews, write failure, ambiguous read-back recovery and protected sources. Owner accepted backup/merge in real HA on v1.0.0-beta.1, including restoration of removed scenes, rotations and API definitions, unchanged existing items, device assignments and restart persistence. Cross-instance entity mapping and protected-header re-entry were not separately physically demonstrated.


## Devices tab (v1.0.0-beta.2 candidate, #20)

The admin-only Designer dashboard reads one snapshot of configured companion entries, shared scenes/rotation definitions, per-device dispatcher state and scoped native ESPHome registry links. Native matching uses the verified prefix/action group or cached MAC, never friendly names. Actual connection state comes from ESPHome's runtime availability when resolved; uncertain connectivity is labeled unknown. Effective Scene and Scene Layer are read from the matching native diagnostic entities, not inferred from selected scene or a rotation step. Ambiguous native matches block writes. Device management actions identify exactly one companion config entry; scene activation uses a stable scene ID under the existing dispatcher lock, while assignment uses the existing catalog revision and epoch invalidation. The normal rotation/notification priority and all native controls remain unchanged. The tab reads HA snapshots every five seconds only while visible, preserves draft selections, discards stale asynchronous poll responses, and disables controls if status cannot be refreshed. No new firmware services or periodic device network requests. Separate links preserve companion/native device ownership.

Host regression exercises device identity, offline and unloaded state, actual diagnostics, targeted writes and stale revisions, and the frontend interactions. Practical two-device acceptance is pending.
