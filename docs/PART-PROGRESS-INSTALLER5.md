# Installer 5 — live-run reliability

A box is checked only after its implementation, relevant tests, and implementation commit are complete. **A checked box is not live-machine validation or a security certification.**

## Optional steps, greeter and consent
- [x] Define `fatal_step` as required/stop (exit 30) and `run_step` as optional/continue (optional failure becomes a recorded skip); remove the greeter from required steps.
- [x] Greeter denial, missing yay, AUR build failure, greetd configuration failure and service-enable failure skip without disabling the existing manager; attempt a system/per-user Hyprland session entry and print the TTY launch command.
- [x] Ask before changes in the TUI and plain flow; show `noctalia-greeter-git` and AUR source; persist `allow_aur_greeter` in plans and accept it through answers. Noninteractive absence/decline skips.
- [ ] End-to-end interactive `--plain` and `--answers` consent verification on a live Arch/BlackArch machine.

## Saved session theme and step count
- [x] Keep Python/Pillow/Jinja dependencies in the required core package transaction before the render step.
- [x] Capture renderer stderr; print last 15 lines, likely cause and retry command; write valid default `~/.config/iarch/theme.json` fallback and report a skip instead of aborting.
- [x] Test missing Python-module and missing-config-directory failures with fake Python; verify fallback JSON parses and chooses `forest-night`.
- [x] Compute `STEP_TOTAL` from numbered flow calls; make alternate theme branches share one counted call; replace the pinned number test with a computed-count assertion.
- [x] Avoid Arch partial upgrades: do not run `pacman -Sy`; refuse pacman and yay transactions when `pacman -Quq` reports outdated installed packages or query errors, print exact full-upgrade/retry commands, and test fake pacman failure/outdated cases.

## PATH behavior and final reporting
- [x] Add login-shell-specific fish/bash/zsh fix text and a one-confirmation profile edit; install a session `environment.d` PATH file and state that it works after the next login.
- [ ] Exercise fish, bash and zsh profile updates interactively and verify the final doctor output has no red PATH warning on each supported live session.
- [x] Final run summary now lists Done, Skipped (reason and next action), Failed, and emits exit 0 (clean), 10 (optional skips), 20 (legacy add-on failure), or 30 (required failure).
- [x] Fake-run assertions cover exit codes 0, 10, 20 and 30.
- [ ] Add automated rollback assertions for required-step failure; no end-to-end rollback is claimed yet.

## Validation and evidence (2026-12-05)
- [x] Fake pacman/yay tests cover no consent, missing yay, package failure, and greeter configuration failure; those paths keep the existing manager untouched.
- [x] Focused suite: 160 tests passed (includes UI PTY/curses, wizard, renderer fallback, exit-code and citation checks).
- [x] Full Python suite: 3,753 tests, 148 skipped, no failures.
- [x] ShellCheck (CI warning threshold), `bash -n`, `tools/audit_installer3.py`, single-file builder test, and `git diff --check` passed.
- [x] Implementation and final exit-code regression committed/pushed as `fcc4ced` and `17a4e94`.
- [x] PR #22 opened from the active branch.
- [x] PR #22 is mergeable; static-checks passed for implementation head `17a4e94` (a documentation-only follow-up updates this evidence tracker).
- [ ] **UNTESTED-LIVE:** BlackArch/Arch hardware run, real package/AUR transactions, display-manager boot/switch/recovery, fish/bash/zsh login environments, serial console and tmux.

No security audit was performed. Full-suite success and mocked installer tests do not establish the safety of a live install; do not infer production readiness without the remaining live checks.
