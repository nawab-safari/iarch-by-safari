# Installer 4 progress

This tracker records verified evidence, not a blanket security certification. A checked item means its implementation and relevant tests have passed; it does **not** mean the installer has undergone a security audit or live production validation.

## Task 1 — real terminal rendering tests
- [x] Add pyte to CI test dependencies.
- [x] Add PTY + pyte tests and golden snapshots at 80x24, 100x30, and 120x40 for all wizard views, ASCII/Unicode, resized screens, and Arch/BlackArch/Fedora report variants.
- [x] Prove every rendered screen's title/step, clean redraw, frame, footer, width, and escape-sequence invariants against the real terminal screen.

## Task 2 — pure renderer and redraw discipline
- [x] Implement `render(state, rows, cols)` as a grid of character/style cells.
- [x] Route pages through a shared renderer/draw path; erase and touch the window each frame and clear on resize.
- [x] Keep screen title/step rendering centralized.

## Task 3 — responsive layout and interactions
- [x] Implement the padded title/progress-dot header and card width rule, with a "What you get" panel at 100+ columns.
- [x] Implement bounded scrolling, visible cursor, more-above/below markers, and persistent footer.
- [ ] Verify pinned group headings and position markers in all long-list cases.
- [x] Wrap content without splitting long words or hyphenated IDs; align hanging indentation.
- [ ] Verify every Summary requirement (counts, expandable theme list, aligned labels, Will change/Will not change) end-to-end in the PTY.
- [ ] Verify all Done guidance end-to-end in the PTY, including install results, backups, login, session/theme switching, and undo.

## Task 4 — style and compatibility
- [x] Cover color/style attributes, reverse-video selected rows, status emphasis, NO_COLOR, and ASCII fallback in renderer tests.
- [ ] Complete explicit 8-color-terminal coverage.
- [x] Cover plain/answers/yes/dry-run, narrow-terminal messaging, quit confirmation, help, and resize across the UI suite.
- [x] Retarget the fake-curses assertions pinned to the old layout; PTY snapshots remain the real-screen acceptance tests.

## Task 5 — validation and delivery
- [ ] Full Python suite green. Latest full run: 3,744 tests, 149 skipped, **2 failures** in `test_iarch_doctor` (`test_no_shell_means_no_delay_either`, `test_probes_are_separated_so_the_stack_is_visible`); the UI-focused suite passed.
- [ ] ShellCheck (not available in the local environment); Bash syntax, Installer 3 audit, builder test, and diff check have passed in the prior validation run.
- [x] Implementation and focused test changes committed and pushed; PR #20 was merged.
- [ ] CI status after merge has not been confirmed from this branch.
- [ ] Real TTY, serial-console, tmux, Fedora DNF, and physical hardware remain **UNTESTED-LIVE**.

## Verified test evidence (2026-12-05)

| Result | Command / coverage | Status |
|---|---|---|
| PTY and renderer focused suite | `.venv/bin/python -m unittest tests.test_install_ui tests.test_install_ui_curses tests.test_install_ui_pty` — 51 tests; pyte 0.8.2 installed in local venv | **PASS: 51/51** |
| Full Python discovery | `python -m unittest discover -s tests` — 3,744 tests, 149 skipped | **NOT GREEN: 2 unrelated `test_iarch_doctor` failures** listed above |
| Installer 3 static audit | `python tools/audit_installer3.py` | **PASS** |
| Single-file builder | `tests.test_installer_modes.InstallerModes.test_single_file_builder_embeds_repo_and_matches_help_and_hash` | **PASS** |
| ShellCheck | `shellcheck install.sh uninstall.sh scripts/*.sh` | **NOT RUN: executable unavailable** |
| Live hardware / terminal matrix | Real TTY, serial, tmux, Fedora DNF and physical hardware | **UNTESTED-LIVE** |

The UI tests passing means these exercised behaviors are tested; it is not a claim that the installer is secure, vulnerability-free, or certified. No security audit or live hardware validation was performed.
