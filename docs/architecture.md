# Architecture (clock preview implemented; scene engine remains a proposal)

## Layers

1. ESPHome/ESP-IDF: GPIO, SPI, WLAN, encrypted API, authenticated OTA, SNTP and preferences.
2. Hardware profile: fixed original pinout, one reset pulse, independent active-low chip selects, serialized drawing.
3. Renderer: native mipi_spi initially, 12.5% RGB565 buffer per screen (~70.3 KiB total pixel storage, excluding other allocations). Benchmark memory, SPI bandwidth and redraw times; switch to a shared tiled buffer external component only if necessary. No LVGL in the baseline.
4. Scene engine: five independent slots or one coordinated five-orb scene, typed widget configs and dirty-state rendering. Native display lambdas may be invoked multiple times per update: no side effects.
5. Control/state: one source of truth for physical buttons, HA entities and API actions. Publish state changes in both directions. Local controls continue without HA.
6. Integration: HA supplies values or pushes typed widget data through bounded API actions. Dynamically selecting an arbitrary HA entity at runtime requires a HA-side dispatcher or equivalent integration, not merely an ESPHome YAML substitution.

## Scene resolution

Persistent base scene (default Nixie Clock) < automation override < temporary notification. Keep base scene separate from effective scene. Overrides have explicit identity, priority and optional expiry; use monotonic elapsed time for durations and allow cancellation. On expiry recompute the effective scene, falling back to the remaining override or base. Do not persist transient layers. Restore saved user preferences after reboot; rate-limit persistent writes.

## Clock

The clock preview uses a procedural Nixie-style fallback, optional locally prepared original photographs and a seven-segment digital face. Three Nixie photo styles share one tiled rendering pipeline. Future visual styles may include VFD (vacuum fluorescent display) and retro hi-fi meter/clock faces. Prefer procedural rendering where practical to preserve application flash. The general scene engine and custom faces remain planned. Use SNTP with configurable timezone; when never synchronized, show an explicit unsynced state rather than invented time. No battery-backed RTC is assumed. Refresh only changed digits/colon, not all five orbs each second. Software brightness is not physical backlight control.

## Planned HA surface

- Select: base scene, clock face, time format.
- Numbers: software brightness, cycle interval; switch: auto cycle, night mode; buttons: next, previous, redraw.
- Read-only effective scene and connection/health state.
- API actions: set scene, show notification, clear override, push validated widget data. Example fields: scene_id, timeout_s, priority, notification_id. Contract to be finalized before implementation.
- No arbitrary remote code execution. Bound string lengths, widget counts, update frequencies and durations.

## Runtime configuration

Start with compiled templates; gradually expose a bounded, versioned scene configuration with persisted settings, without reflashing. A runtime editor or HA-side UI is a later milestone, not a requirement for hardware bring-up. Do not promise unlimited graphics storage on 4 MB flash.
