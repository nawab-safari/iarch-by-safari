# Premium Customization — Part 1 progress

- [x] **1. Look record.** Complete schema and effective projection from the selected theme pack and current Settings fields; verified in `test_premium_look_core`. Commit `4d2a50b`.
- [x] **2. Safe template engine.** Transactional engine, manifest schema, dry-run, bounded validators/reload/verify argv, five rotating backups, drift reporting and ten-minute undo are implemented and tested. Fish and Kitty adapters are shipped; prompt samples are read-only and Thunar/bar/dock/wallpaper safely skip without verified render contracts. Fish and Kitty live behavior remains UNTESTED-LIVE. Commit `344b654`.
- [x] **3. `iarch-look` CLI.** `status`, JSON status, `apply --dry-run`, apply, diff, revert, preview, doctor, undo, and enable switches; CLI behavior is temp-HOME tested. Commit `1574d37`.
- [x] **4. Settings Apps and Terminals page.** Seven searchable app cards, enable switches, status, Preview, Open config folder, confirmation-gated Revert, icon coverage, and compiled Urdu strings. UI is untested live (`LOOK-03`). Commit `a880ce7`.
- [x] **5. Palette helpers.** WCAG contrast guard with deterministic audit and seven golden exporters. Commit `180a09f`.
- [x] **6. Tests and docs.** Schema/engine/CLI/UI/export/localization tests; `docs/LOOK-CORE.md`, `docs/LOOK-ADD-APP.md`, `docs/design/part1.md`, folder READMEs, and `docs/UNVERIFIED.md` updated. Committed with the report below.
- [ ] **Current final verification.** `docs/PART-REPORT-P1.md`; earlier full suite passed in a dependency-equipped environment. Current environment lacks `jsonschema`, so schema-dependent full-suite checks remain blocked; focused Part 1 tests pass (17 tests, 1 skipped).
