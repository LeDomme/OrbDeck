# Architecture (clock and initial scene layers implemented)

## Layers

1. ESPHome/ESP-IDF: GPIO, SPI, WLAN, encrypted API, authenticated OTA, SNTP and preferences.
2. Hardware profile: fixed original pinout, one reset pulse, independent active-low chip selects, serialized drawing.
3. Renderer: native mipi_spi initially, 12.5% RGB565 buffer per screen (~70.3 KiB total pixel storage, excluding other allocations). Benchmark memory, SPI bandwidth and redraw times; switch to a shared tiled buffer external component only if necessary. No LVGL in the baseline.
4. Scene engine: five independent slots or one coordinated five-orb scene, typed widget configs and dirty-state rendering. Native display lambdas may be invoked multiple times per update: no side effects.
5. Control/state: one source of truth for physical buttons, HA entities and API actions. Publish state changes in both directions. Local controls continue without HA.
6. Integration: HA supplies values or pushes typed widget data through bounded API actions. Dynamically selecting an arbitrary HA entity at runtime requires a HA-side dispatcher or equivalent integration, not merely an ESPHome YAML substitution.

## Scene resolution

Implemented preview: persistent Clock Face < one automation face override < one temporary text notification. Each transient layer is replaceable independently; durations use unsigned monotonic elapsed time and expire even when hidden. Overrides support zero duration (until cleared), notifications always expire. Both layers are volatile and cleared on reboot. The base selection remains separate from the effective face. Multiple simultaneous overrides, IDs and arbitrary priorities are future work.

## Clock

The clock preview uses a procedural Nixie-style fallback, optional locally prepared original photographs and a seven-segment digital face. Three Nixie photo styles share one tiled rendering pipeline. Future visual styles may include VFD (vacuum fluorescent display) and retro hi-fi meter/clock faces. Prefer procedural rendering where practical to preserve application flash. An initial five-slot Widgets override accepts bounded text, value, unit, accent color and optional progress independently per panel. Data is volatile, with monotonic per-slot expiry and stale/empty display states. Identical pushes renew TTL without redraw. Procedural gauge, progress, status and graph styles share the pixel font and slot state. Graph data is supplied by HA as up to 32 normalized points; no local history database. Additional custom faces remain planned. Use SNTP and native API time synchronization as independent inputs to the same system clock, with a shared explicit configurable timezone; when never synchronized, show an explicit unsynced state rather than invented time. No battery-backed RTC is assumed. Refresh only changed digits/colon, not all five orbs each second. Software brightness is not physical backlight control.

## Planned HA surface

- Select: base scene, clock face, time format.
- Numbers: software brightness, cycle interval; switch: auto cycle, night mode; buttons: next, previous, redraw.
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

Automatic artwork is a build-only external component imported from the same package checkout. The default core configuration generates all 36 glyphs using Pillow and a bounded raw LZ4 tile encoder, retaining the existing C++ decoder and renderer. Original upstream files are fetched by pinned revision and verified against Git blob hashes; generated OrbDeck PNGs are repository source inputs. No external runtime service is added. CLI builds can retain their procedural baseline or select a custom header.

The beta 3 designer implements the firmware widget raster in integer canvas coordinates, reusing the 54 bitmap glyph patterns, text bands and gauge coordinates derived from the C++ source. A source-parity test guards these tables. It quantizes colors to RGB565, clips the 240 × 240 canvas to a round panel, and uses the same graph normalization and sensor fallback. Beta 4 shares the dispatcher’s Recorder history helper via an admin-only WebSocket endpoint; requests are bounded to supported windows, cached by entity/window in the browser, and limited to five in flight per panel. Live fallback and physical display response remain distinct; no device writes occur during preview.
