# Part 3 — Kitty (A Premium Terminal Experience)

## Status

**Implementation complete for Part 3, with safe fallbacks and UNTESTED-LIVE items documented.** Managed Kitty configuration, Terminal Settings, theme/preset integration, restricted helpers, generated docs and tests are in place. The built-in tab renderer is the documented safe fallback; absent optional tools (including foot) are skipped rather than installed or guessed. No application or dependency was installed.

## Done (repository-level evidence)

- Modular fragments under `data/templates/kitty/` and a managed include preserve the user's existing Kitty configuration; generated configuration follows the existing transaction/backup path.
- `data/design/kitty-options.json` pins Kitty v0.51.1 source. The checker confirms **59 emitted directives** against that registry. Version 0.51.1 is the supported-version floor, not verified per-option introduction metadata.
- Schema-backed terminal settings, preview controls, tab numbering, font size/ligature controls, padding, opacity, layouts, cursor settings, and theme presets.
- Nerd-font/emoji symbol maps; shell integration, hints, scrollback pager wrapper, socket-only remote-control helper, session examples, image-preview wrapper, paste safety, and key conflict checking.
- Shared look/theme colors and data-backed Classic/Dynamic presets. Dynamic opacity projects into compositor output when the theme is rendered.
- Focused validation in the current environment: **338 tests passed, 11 skipped** across look engine, Kitty, keybind/launcher, Settings, Part 3/4 acceptance and related services; Kitty dropdown launch/move/reuse/toggle tests use a fake compositor runner.
- Option checker: 59 directives; conflict checker: 15 Kitty-local mappings with no recorded global collision. Dynamic pack check, cheatsheet `--check`, shell syntax checks, and `git diff --check` pass.
- Documentation: `docs/TERMINAL.md`, `docs/TERMINAL-KEYS.md`, `docs/TERMINAL-CAPTURE.md`, and `docs/UNVERIFIED.md`.

## Remaining caveats

- The implementation intentionally uses Kitty's built-in powerline tab style as the safe fallback; the acceptance does not require a custom pill renderer when this fallback is used, so custom pill logic tests do not apply.
- No foot installation was available to probe; optional foot-equivalent output was safely skipped rather than guessed.
- Classic and Dynamic theme renderers now project the selected/custom Kitty opacity into the compositor rule for both normal and dropdown Kitty classes; output construction is tested. The Kitty Settings Apply action itself does not trigger a full compositor theme transaction, so live compositor update still requires theme reapply.
- The locked `SUPER+CTRL+J` shortcut now invokes `iarch-kitty-dropdown`; the helper uses fake-runner tests for launch, placement, reuse and toggle sequencing. Actual Hyprland/Kitty placement remains UNTESTED-LIVE.
- Per-option introduction versions are unavailable from the pinned source; v0.51.1 is the supported-version floor, not per-option introduction metadata.
- Preview/reset/Undo is implemented through the existing Settings transaction but still needs live UI verification.

## Full-suite gate and UNTESTED-LIVE

A prior full discovery run in the earlier repository test environment completed **3,743 tests, 222 skipped, 0 failures** after the Kitty wrapper linker fix. In the current environment the full run is blocked: `jsonschema` is absent and the Dynamic-theme validation path generates failures/errors across dependent tests. Do not treat the earlier run as validation of the latest dropdown/helper edits; current focused tests and static checks are recorded below.

`kitty`, `kitten`, `fish`, `foot`, and `shellcheck` were unavailable. Kitty parsing/runtime, actual socket permissions and remote operations, live recolor, compatibility against installed Kitty versions, visual contrast/accessibility, pager invocation, Settings Undo in a running UI, and compositor opacity behavior on a live desktop remain **UNTESTED-LIVE**. See `docs/UNVERIFIED.md` and `docs/TERMINAL-CAPTURE.md` for manual checks.
