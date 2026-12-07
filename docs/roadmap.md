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

## Non-goals initially

New PCB, mandatory external services, LVGL, arbitrary on-device scripting, auto daily builds and distribution of unverified third-party Nixie graphics. Preserve the original form factor and keep the original clock use case central.
