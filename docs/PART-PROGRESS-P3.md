# Premium Customization — Part 3 progress

Part 3 implementation is complete with documented safe fallbacks; live system behavior and the current environment's schema-dependent full gate remain unverified. See `docs/PART-REPORT-P3.md` and `docs/UNVERIFIED.md`.

- [x] **1. Modular Kitty config** — managed includes, preserve user `kitty.conf`, pinned option registry and generated-fragment checks. The 0.51.1 floor is a supported-version floor, not per-option introduction metadata.
- [x] **2. Visual design (safe fallback)** — schema-backed font, padding, built-in Kitty powerline tab style (the safe fallback rather than a custom pill protocol), cursor, opacity, layouts, Nerd/emoji symbol maps, and shared theme colors. Both theme renderers project Kitty opacity into compositor output; live URL/scrollbar appearance and compositor update behavior remain unverified.
- [x] **3. Productivity and safety (implementation complete)** — shell integration, hints, safe pager wrapper, socket-only remote control helper, sessions, image wrapper, paste safety, and conflict checker. `SUPER+CTRL+J` now calls the fixed `iarch-kitty-dropdown` helper; fake-runner tests cover launch/move/reuse/toggle. Actual Kitty socket permissions and compositor window placement remain UNTESTED-LIVE.
- [x] **4. Theme integration** — shared look integration and data-backed Classic/Dynamic terminal presets. Optional foot output safely skips because foot is absent; live recolor remains UNTESTED-LIVE.
- [x] **5. Terminal Settings** — preview and schema-backed controls; preserve/reset/Undo via existing Settings transaction. UI rollback behavior remains UNTESTED-LIVE.
- [x] **6. Tests and docs** — option registry, key conflict and cheat-sheet drift checks, socket/recolor fakes, terminal docs and capture checklist. No foot output or custom-tab logic tests are required for the absent optional adapter and built-in style fallback.
- [x] **Report drafted** — `docs/PART-REPORT-P3.md` separates implemented, partial, and UNTESTED-LIVE items.
- [ ] **Current full-suite gate** — earlier full discovery passed 3,743 tests/222 skipped in the dependency-equipped environment. Current system Python lacks `jsonschema`; its full-suite run cannot pass schema-dependent tests. The latest focused aggregate passes **338 tests, 11 skipped**, and static checks pass. Do not claim a current full-suite pass.
