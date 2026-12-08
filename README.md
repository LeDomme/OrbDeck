# OrbDeck

<p align="center">
  <img src="custom_components/orbdeck/brand/logo@2x.png" alt="OrbDeck" width="600">
</p>

**Your data. Your orbs. Your way.**

OrbDeck is an independent, local-first ESPHome firmware project for the original five-display [Info Orbs](https://github.com/brettdottech/info-orbs) hardware. No PCB modifications are planned for the original hardware profile.

> **Development status:** experimental clock preview. Five displays, noise-free startup, 20/40 MHz SPI, all three buttons, Wi-Fi, encrypted API and OTA were verified on one unit. The initial clock preview with original photo assets compiled and displayed correctly on one unit after the C++ state fix. The user confirmed all three Nixie designs, interleaved redraw and the nine initial scene tests on hardware. The user confirmed faster startup time synchronization via the second native API time source and the first live widget display and degree sign on hardware. All five procedural widget styles were displayed on hardware. The companion was installed through Marketplace, and entity selection, persisted configuration, live updates, return to clock and automatic data delivery after a full HA restart were confirmed. All five widget types were subsequently exercised with HA entities, including the graph and progress helper. Named scene migration, editing, duplication, deletion, switching, real-time updates and restoration after HA restart were confirmed. Scene rotation was confirmed on hardware and all 33 companion unit tests passed for v0.2.0.

## Goals

- Preserve the original hardware, all three buttons and the Nixie clock experience.
- Native Home Assistant integration: every physical control has a remote equivalent.
- Standalone clock using SNTP and optional native API time synchronization, with no mandatory cloud or HA connection after time sync.
- Independent orbs and coordinated five-orb scenes; runtime configuration where practical.
- Temporary notifications and automation-driven scenes with automatic return to the previous/default view.
- Native ESP-IDF toolchain, not PlatformIO.

## Start developing

See [development and flashing](docs/development.md), [hardware](hardware/README.md), [architecture](docs/architecture.md), [roadmap](docs/roadmap.md) and [agent instructions](AGENTS.md).

The first target is [firmware/orbdeck-test.yaml](firmware/orbdeck-test.yaml). It now offers Nixie Info Orb, Nixie, Nixie HD, Digital and Test Pattern scenes, SNTP time, persistent clock settings, local buttons, a remote redraw button and runtime diagnostics. See [development](docs/development.md) for optional local preparation of the original Info Orbs Nixie photographs. The initial scene layer preview adds temporary face overrides and five-character notifications through native HA actions, with automatic return to the base clock. The Widgets override accepts independent live text/value/progress data for each orb with expiration and stale state handling; procedural gauge, status, progress and graph styles are available in the next preview. See the development guide for examples. The initial [Home Assistant companion integration](docs/home-assistant.md) offers UI-configured entity bindings for all five widgets and event-driven and periodic data delivery using the native ESPHome actions, configurable Recorder-backed graphs, optional threshold colors and status mappings, named widget scenes, and a first experimental visual editor. This is a preview, not a production release. See [the changelog](CHANGELOG.md) for versioned companion updates.

## Home Assistant Marketplace

Install the experimental OrbDeck companion through Home Assistant 2026.11 or later. The ESPHome device must already be connected and run the current widget firmware.

[![Open OrbDeck in the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=LeDomme&repository=OrbDeck&category=integration)

Alternatively, in **Settings > Marketplace > Add from link**, enter `https://github.com/LeDomme/OrbDeck` and select Integration if prompted. See the [companion setup guide](docs/home-assistant.md). This is a community integration, not part of Home Assistant Core.

## Attribution and license

Original hardware design by Brett / brettdottech and Info Orbs contributors. The unmodified upstream hardware sources are vendored under [hardware/info-orbs](hardware/info-orbs) from the exact revision documented in [hardware/README.md](hardware/README.md). OrbDeck is an independent project, not affiliated with or endorsed by the original authors.

Distributed under [AGPL-3.0](LICENSE). Upstream copyright and license notices remain intact. Original clock graphics and third-party fonts will be reviewed separately before redistribution.
