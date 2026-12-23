# Shared Look Core — Part 1

Part 1 establishes one **effective** semantic record without creating a second source of truth. `data/look/default.json` and `data/schemas/look.schema.json` define the complete record shape (semantic palette plus 16 ANSI colours, fonts, shape, effects, icon theme/folder mode, cursor, motion and app preset IDs). `iarch_settings.look.record.effective()` maps the selected existing theme pack and current Settings values into that shape; the selected pack's palette, font families, shape and app mapping remain the authority. A canonical schema-shaped `~/.config/iarch/look.json` overrides the derived result. The earlier Part UI export envelope is accepted as settings input and projected through the existing selected theme pack.

`iarch_settings.look.core` validates closed semantic color roles, performs literal variable substitution only (`{{ palette.accent }}`, `.hex`, `.rgb`), rejects malformed/unknown values, confines manifest targets below the selected home, preserves bytes outside a single managed marker block, content-addresses backups and writes atomically. `engine.Engine` renders to an isolated directory, validates proposed bytes before applying, runs argv-list reload and optional verification hooks, and restores every prior file if a later write/reload/verification fails. Backups are capped at five per target. The apply journal supports one ten-minute `undo`; `revert APP` restores a single app. Templates are never executed and no shell string is constructed.

## The CLI

`iarch-look status [--json]` and `doctor [APP]` inspect installed tools, enabled switches, managed blocks and drift. `apply [APP...] --dry-run` lists exact target paths, safe skips and reload argv; `apply` validates then applies. `diff APP` prints a unified diff. `preview [APP]` prints the effective palette, while `preview --output-dir DIR` renders the selected outputs under a caller-owned scratch directory. `revert APP|--all`, `undo`, and `enable APP on|off` are explicit write operations. The per-app switch record is `~/.config/iarch/apps.json` (schema `data/schemas/apps.schema.json`), mirrored to the Settings `look_apps` fields so the CLI and Settings page read the same choice.

## Palette helpers

`iarch_settings.look.palette` provides WCAG relative luminance and contrast arithmetic, deterministic foreground adjustment toward the nearest black/white endpoint, and a per-pair adjustment audit attached to the effective record. Stable exporters produce kitty color lines, fish color variables, Starship palette TOML, GTK named colors, a Thunar CSS-variable palette, shell-bar TOML tokens and a wallpaper accent JSON payload. Exact exporter strings are golden-tested. Consumers must still respect each target app's syntax/version and use a reviewed manifest before writing an output.

## App surface and current verified coverage

The Apps and Terminals Settings page is in `pages/apps.py`: seven searchable cards, each with a recorded enable switch, a status reader, Preview, Open config folder and a confirmation-gated Revert. The catalog is Urdu-translated in `iarch/settings-app/po/ur/LC_MESSAGES/iarch-settings.po` and compiled deterministically by `tools/compile_po.py` (CI checks source/binary drift).

Only fish currently has a reviewed manifest, writing the dedicated `~/.config/fish/conf.d/90-iarch-look.fish` include. Every other app card is explicit about safe-skip/not-managed status until that app's own part adds a verified adapter. This is a deliberate boundary: no Kitty, Thunar, bar, dock or wallpaper command/key is guessed here. `docs/LOOK-ADD-APP.md` describes the five-step verified adapter contract. Live fish parsing/colors and user-config behavior are `LOOK-01`; the cross-version look round trip is `LOOK-02` in `docs/UNVERIFIED.md`.
