# OrbDeck

**Your data. Your orbs. Your way.**

OrbDeck is an independent, local-first ESPHome firmware project for the original five-display [Info Orbs](https://github.com/brettdottech/info-orbs) hardware. No PCB modifications are planned for the original hardware profile.

> **Development status:** hardware bring-up (v0.0.1). The test configuration is experimental, not a replacement for the original clock firmware yet. Configuration validation and compilation passed in [CI](https://github.com/LeDomme/OrbDeck/actions/runs/47721578103) on ESPHome 2026.11.0. The initial hardware test passed five-panel addressing, colors, Wi-Fi, encrypted API and OTA on one unit. Startup blanking and the new diagnostic build still require hardware testing.

## Goals

- Preserve the original hardware, all three buttons and the Nixie clock experience.
- Native Home Assistant integration: every physical control has a remote equivalent.
- Standalone clock using SNTP, with no mandatory cloud or HA connection after time sync.
- Independent orbs and coordinated five-orb scenes; runtime configuration where practical.
- Temporary notifications and automation-driven scenes with automatic return to the previous/default view.
- Native ESP-IDF toolchain, not PlatformIO.

## Start developing

See [development and flashing](docs/development.md), [hardware](hardware/README.md), [architecture](docs/architecture.md), [roadmap](docs/roadmap.md) and [agent instructions](AGENTS.md).

The first target is [firmware/orbdeck-test.yaml](firmware/orbdeck-test.yaml). It displays five distinct colors and 1–5 white dots, exposes the three button states through ESPHome, and provides a manual redraw button and runtime diagnostics. It is not the final application.

## Attribution and license

Original hardware design by Brett / brettdottech and Info Orbs contributors. The unmodified upstream hardware sources are vendored under [hardware/info-orbs](hardware/info-orbs) from the exact revision documented in [hardware/README.md](hardware/README.md). OrbDeck is an independent project, not affiliated with or endorsed by the original authors.

Distributed under [AGPL-3.0](LICENSE). Upstream copyright and license notices remain intact. Original clock graphics and third-party fonts will be reviewed separately before redistribution.
