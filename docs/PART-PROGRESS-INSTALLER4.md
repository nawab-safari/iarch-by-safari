# Installer 4 progress

Tasks remain unchecked until their implementation, tests, and commit are complete.

## Task 1 — real terminal rendering tests
- [ ] Add pyte to CI test dependencies.
- [ ] Add PTY + pyte tests and golden snapshots at 80x24, 100x30, and 120x40 for all wizard views, ASCII/Unicode, resized screens, and Arch/BlackArch/Fedora report variants.
- [ ] Prove every rendered screen's title/step, clean redraw, frame, footer, width, and escape-sequence invariants against the real terminal screen.

## Task 2 — pure renderer and redraw discipline
- [ ] Implement `render(state, rows, cols)` as a grid of character/style cells.
- [ ] Route every page through one renderer/draw path; erase and touch the card each frame and clear on resize.
- [ ] Keep screen title/step rendering centralized.

## Task 3 — responsive layout and interactions
- [ ] Implement the padded title/progress-dot header and card width rule, with a "What you get" panel at 100+ columns.
- [ ] Implement bounded scrolling, visible cursor, position/more markers, pinned group headings, and always-visible footer.
- [ ] Wrap without splitting long words or hyphenated IDs; align hanging indentation.
- [ ] Implement compact two-column Summary, counts, expandable theme list, and Will change/Will not change sections.
- [ ] Complete Done screen guidance: installed scope, backups, login, session/theme switching, and undo.

## Task 4 — style and compatibility
- [ ] Preserve color pairs, reverse-video selected row, visible marker, status coloring, dim hints, NO_COLOR, and 8-color fallback.
- [ ] Preserve plain/answers/yes/dry-run, narrow-terminal message, quit confirmation, help, and resize behavior.
- [ ] Retarget only tests that pin old layout, documenting each reason.

## Task 5 — final validation and delivery
- [ ] Full Python and shell suites, ShellCheck, Bash syntax, Installer 3 audit, builder tests, and diff check.
- [ ] Commit and push; verify PR mergeability and green CI.
- [ ] Real TTY, serial-console, tmux, Fedora DNF, and hardware remain UNTESTED-LIVE unless actually exercised.
