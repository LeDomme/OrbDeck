# OrbDeck contributor and agent instructions

- Read README.md, docs/architecture.md, docs/roadmap.md and hardware/README.md before changes.
- Use English for project documentation, code, identifiers, commit messages and issue text.
- Preserve the original ESP32/GC9A01 wiring; do not silently change GPIO assignments or require PSRAM.
- Use native ESP-IDF and ESPHome; no PlatformIO, no mandatory cloud, no LVGL until justified by measurements.
- Shared reset happens exactly once before panel initialization. Keep all five CS lines inactive before SPI writes. Never assign the shared reset to each individual panel.
- Prefer ESPHome built-ins and small, focused external components only when needed. Keep rendering pure; chunked buffers may invoke a lambda multiple times.
- Nixie and digital clock are first-class requirements. Maintain standalone timekeeping, preserve default scene across reboot, and expose equivalent local/HA control.
- Do not persist transient notification state. Avoid frequent flash writes. Avoid blocking network calls and full-screen redraws on every loop.
- Never commit real secrets, flash dumps or private device logs. Use the CI-only sample secrets. Verify license and provenance of any copied assets.
- Run config validation and compilation with the pinned version; record hardware tests separately. Never claim successful compilation or physical testing without evidence.
- Keep CI manual by default; do not create periodic builds, long-retention artifacts or releases without approval.
- Keep changes small and use issues to track unresolved risks.
- Treat docs/roadmap.md as the authoritative ordered development plan. Before implementation, identify the active milestone and next task. Do not add out-of-scope features or advance to later milestones without explicit project-owner agreement; update the roadmap when priorities change. Record implementation and physical validation separately, and close completed issues only after documenting any remaining acceptance checks.
- README.md is the primary end-user manual, not a historical development log. Keep its feature list, quick start, installation, controls, scene/widget usage, automation examples, update instructions and troubleshooting accurate. Every user-visible feature, configuration or behavior change must update README.md in the same change (and the relevant detailed docs and changelog). Distinguish tested release features from beta features and plans; do not claim unperformed tests. Check the README for accuracy before each release.
- Write user-facing documentation for Home Assistant users without programming or ESPHome experience. Start with simple numbered instructions, explain unfamiliar terms and expected outcomes, and link to separate advanced details and troubleshooting. Preserve sufficient technical depth without making it a prerequisite for routine installation, configuration or updates. Use screenshots only when verified and useful.
- Run the manual secret scan before accepting changes. Never publish scanner reports or credential values; document false positives narrowly, rotate any exposed real credential, and do not rewrite history or published tags without owner approval.
