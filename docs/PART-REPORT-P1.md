# Part 1 — Look Core (one record, safe templates, per-app control)

**Outcome: Part 1 implementation delivered.** The record, safe engine, CLI, Apps and Terminals page, palette guard/exporters, tests and documentation are in place. Fish and Kitty have active managed adapters; optional app cards without verified renderers are safely skipped rather than guessed, per the task's safety requirement. Kitty's registry is pinned and mechanically checked. Earlier full-suite tests passed in the repository test environment; current full-suite verification is blocked because system Python lacks `jsonschema`. No live GTK or fish session was available, so interactive behavior remains UNTESTED-LIVE.

## Task outcomes

**Final PDF re-audit:** `app_settings.load()` now rejects unknown per-app IDs and non-boolean values both in `apps.json` and the Settings `look_apps` overrides, and `set_enabled()` rejects truthy non-booleans rather than coercing them. The Apps and Terminals acceptance surface is covered by status/preview/revert and icon/search/Urdu plan tests. Remaining adapters that lack verified render contracts continue to skip safely as specified.

| Task | Outcome | Proof |
| --- | --- | --- |
| 1. Look record | **Done** | `data/look/default.json` and `data/schemas/look.schema.json` define semantic palette (including 16 ANSI colors), fonts, shape, effects, icons/folder mode, cursor, motion, app preset IDs and contrast-adjustment audit. `iarch_settings.look.record.effective()` projects values from the selected existing theme pack and current Settings instead of copying theme data into a second runtime authority. Canonical schema-shaped `~/.config/iarch/look.json` overrides that projection. `tests/test_premium_look_core.py`. Commit `4d2a50b`. |
| 2. Safe template engine | **Done** | `iarch_settings.look.engine.Engine` uses confined targets, literal substitutions, one managed block, atomic files, content-addressed five-backup rotation, proposed-output validation in a scratch file, argv-only reload/verify hooks, whole-apply rollback, drift status, render-to-scratch, per-app revert and ten-minute undo. Manifest schema is `data/schemas/template-manifest.schema.json`. Fish and Kitty are active manifests (`data/templates/fish/`, `data/templates/kitty/`); unsupported app cards safely report no verified adapter and do not write, as required. No app install or guessed config key. `tests/test_premium_look_engine.py`. Commit `344b654`. |
| 3. `iarch-look` CLI | **Done** | `status [--json]`, `apply [APP...] [--dry-run]`, `diff APP`, `revert APP|--all`, `preview [APP]`, `preview --output-dir DIR`, `doctor [APP]`, `undo`, `enable APP on|off`. `scripts/iarch-look.sh` is linked by `scripts/iarch-link-cli.sh`. Missing apps/manifests are clearly skipped. Temp-HOME CLI tests: `tests/test_premium_look_cli.py`. Commit `1574d37`. |
| 4. Apps and Terminals page | **Done (plan and controls), UNTESTED-LIVE (rendering)** | `pages/apps.py` adds seven searchable cards with setting-backed switches, a status reader, Preview, Open config folder and confirmation-gated Revert. Actions resolve only through `services.look_apps`; config opening uses an argv list. `settings-symbolic` is registered and generated, icon/name/search coverage is tested; Urdu `.po` and generated `.mo` are checked by CI. Tests: `tests/test_premium_apps_page.py`, `tests/test_icons.py`, `tests/test_settings_pages.py`, `tests/test_premium_look_i18n.py`. Commit `a880ce7`. |
| 5. Palette helpers | **Done** | `look.palette` implements WCAG relative luminance/contrast, deterministic nearest black/white text correction, and a per-pair audit in the effective record. Golden exporters cover kitty, fish, Starship, GTK named colors, Thunar CSS variables, bar tokens and wallpaper accent JSON. `tests/test_premium_palette.py`. Commit `180a09f`. |
| 6. Tests and docs | **Done** | `docs/LOOK-CORE.md`, `docs/LOOK-ADD-APP.md`, `docs/design/part1.md`, `data/look/README.md`, `data/templates/README.md`, fish adapter README, `iarch_settings.look` README and PO README. UI review has exact live steps in `docs/UNVERIFIED.md`. Focused coverage includes record/schema, template safety, traversal, rollback, undo expiry/path guard, per-app switches, CLI temp HOME, page plan, icon coverage, translation and exporter goldens. |

## Verification

- Historical full suite (the earlier local test environment with CI dependencies): **3,723 tests OK, 222 skipped**. In the current environment `/tmp/pdfenv` and `.venv` are absent and system Python lacks `jsonschema`; the latest full-suite attempt is blocked by schema-dependent failures/errors. This is not a current clean full-suite claim.
- Historical focused Part 1/Settings run — **233 tests OK, 1 skipped**. Current focused Part 1 suite (`look_core`, `look_engine`, CLI, Apps page, palette and i18n) — **17 tests, 16 passed, 1 skipped** (optional `jsonschema` unavailable).
- `python3 tools/render_ui_css.py --check` — pass.
- `python3 tools/vendor_icons.py --check` — **130 icons match**.
- `python3 tools/naming_audit.py --check` — **161 occurrences, all allowlisted**.
- `python3 tools/notices.py --check` — pass.
- `python3 tools/compile_po.py --check` — compiled catalogue matches PO.
- `bash -n scripts/iarch-look.sh scripts/iarch-link-cli.sh` — pass.
- `shellcheck scripts/iarch-look.sh` — pass. Running ShellCheck on the pre-existing linker also reports its existing SC2016 line 299; that line is unrelated and unchanged.
- `git diff --check` — pass.

## UNTESTED-LIVE and exact steps

1. **LOOK-01 — fish:** this sandbox has no fish executable/session, so parser and interactive colors were not observed. On a disposable user account with fish installed: `iarch-look apply --dry-run`; `iarch-look apply fish`; start a new interactive fish and inspect colors; edit text inside the managed block and confirm `iarch-look status --json` reports drift; run `iarch-look undo` and confirm the previous bytes return.
2. **LOOK-02 — exported look round-trip:** export a look in Settings, inspect selected theme/font values, run `iarch-look preview`, then import/export again and compare the three existing Part UI blocks. Do this on a backup of the user's config.
3. **LOOK-03 — Apps and Terminals window:** launch Settings in a GTK session, search `kitty`, toggle its switch, use Preview and Open config folder, invoke Revert and cancel once then confirm once; repeat in Urdu RTL. No window was rendered here.

## Risks / boundary

- **Adapters for prompt, Thunar, bar, dock and wallpaper are not yet present.** Their cards and engine contracts exist; each is safely skipped until its syntax, include mechanism, supported version and reload/readback can be verified. Kitty's adapter arrived in Part 3. This remains the primary Part 1 limitation.
- The new Apps and Terminals page's GTK focus order, visual contrast and confirmation dialog have plan/icon/locale tests but still need a real session.
- `LOOK-02` requires validating that the Part UI's older export envelope maps every intended field; the adapter currently projects its theme and Settings values without claiming every block is portable.

## Suggested commit message

`Part 1: add the shared look record, safe adapters, CLI and Apps page`
