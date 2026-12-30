# Installer 5 — live-run reliability

Checklist boxes stay unchecked until the implementation, regression tests, and commit are all complete.

## Work items
- [ ] Classify every installer step required/optional; optional failures are skipped, continue install, preserve existing display manager, register Hyprland session where possible, show TTY start instructions; return 10 when completed with skips and reserve rollback/stop for required failures.
- [ ] Ask and record AUR greeter consent before changes in wizard, plain, and answers plans; missing noninteractive consent skips the greeter clearly.
- [ ] Make saved-theme rendering resilient: ensure Python dependencies first, capture stderr, show final 15 lines and actionable cause/command, write valid default `~/.config/iarch/theme.json` fallback; test missing modules and missing config.
- [ ] Derive step total from the actual run-step list and test computed count.
- [ ] Add per-login-shell PATH guidance/application with one confirmation; detect session environment file and avoid false red doctor warnings.
- [ ] Final summary groups Done, Skipped (reason + exact command), Failed and uses exit codes 0/10/20/30.
- [ ] Fake pacman/yay/python coverage for all requested paths; full suite and shell/static/build checks pass.
- [ ] Commit/push to active branch, open PR, report PR, test counts, UNTESTED-LIVE in three lines.

## Validation state
- No Installer 5 items are checked yet. Real BlackArch machine is not available here; all physical-machine behavior remains UNTESTED-LIVE until exercised.
