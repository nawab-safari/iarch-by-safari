# Premium Customization PDF — Part 3: Kitty

## Acceptance status

**Repository implementation complete; live runtime acceptance remains UNTESTED-LIVE.** Kitty is treated as the PDF's Part 3, not the repository roadmap's Part 3/4 labels.

## Evidence

- Managed, modular Kitty templates preserve user-owned configuration and produce dedicated fragments for fonts, window, tabs, layouts, keys, mouse behavior, shell integration, colors and sessions.
- Terminal settings are schema-checked, with preview/apply/undo through the settings transaction; Kitty directives are checked against the pinned 0.51.1 source registry.
- The built-in Kitty `powerline` tab renderer is the safe supported fallback. No custom renderer is deployed. Cursor trail is configured via the validated setting and conservative default.
- Restricted socket-only helpers, dropdown scratchpad helper, generated key documentation and global shortcut collision checks are covered by fake-runner tests.
- Verification during this turn: `tests.test_kitty_terminal` and related acceptance checks passed; the grouped run passed 63 tests. Option checker reports 59 directives and the key checker reports 15 mappings without recorded global collisions.

## UNTESTED-LIVE

Kitty parsing on the installed version, live socket permissions, remote control, actual dropdown placement, rendering/contrast, cursor trail feel and Settings Apply/Undo in a running GTK session require a target desktop. The optional `foot` adapter is not claimed. See `docs/UNVERIFIED.md` and `docs/TERMINAL-CAPTURE.md`.
