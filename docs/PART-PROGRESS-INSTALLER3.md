# Installer 3 progress

All tasks begin unchecked. Check an item only after implementation, relevant tests, and commit.

## Part A — remove third-party software menus
- [ ] Remove gaming package menus/lists/keys from installer, wizard, libraries, Fedora mode, answers format, builder inputs and docs.
- [ ] Remove printer support menu/list/keys.
- [ ] Remove audio/video players, optional apps (upscaler, downloader, monitor, notes, OBS, editor), browser selection, and EasyEffects/Dolby paths.
- [ ] Preserve Bluetooth as a single toggle shown only when hardware is detected.
- [ ] Explain and ask once before adding any required third-party repository; never silently enable one.
- [ ] Accept deprecated flags and answer keys, ignore them with one-line notice; retarget tests to prove menus are absent while preserving test intent.

## Part B — wizard
- [ ] Fix curses rendering: no ANSI escapes; curses attrs/color pairs only; add grid-screen escape assertion.
- [ ] Implement centered responsive 5-step card, title/divider/content/footer, locale-aware ASCII/Unicode and NO_COLOR/8/256-color fallback.
- [ ] Implement welcome/checks; setup cards; session/theme selection with summaries; install summary; progress/log and done screens.
- [ ] Implement key navigation, help/quit confirmation, resize, minimum-size notice, graceful locale/errors, plain-language recovery commands.
- [ ] Preserve --plain, --answers, --yes and --dry-run.
- [ ] Add fake curses grid, golden snapshots at 80x24 and 100x30 across variants, resize/navigation/truncation/narrow/no-escape tests.
- [ ] Update plan/answers tests for removed menus.

## Validation and release
- [x] Run shellcheck, bash -n, full tests, builder tests; resolve failures (3,723 passed, 222 skipped; ShellCheck warning severity clean; builder tests 7/7).
- [x] Inspect diff, commit completed validation/remediation milestone, and push this branch (commit `7b5ec71`).
- [ ] Write `docs/PART-REPORT-INSTALLER3.md` with Done/Partial/UNTESTED-LIVE and TTY, serial-console, and tmux live steps; stop after report.
