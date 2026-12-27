# Installer 3 completion report

**Automated status: PASS. Live-machine status: UNTESTED-LIVE.** This report records the verification run completed on the current branch after the source-approval, compatibility, UI, and validation fixes. No live terminal or real-machine installation is claimed.

## Requirement evidence

| Requirement | Status | Evidence |
|---|---|---|
| Retire third-party application menus/options and their plan inputs across installer surfaces | Done (automated) | `tools/audit_installer3.py`, plan/answers scope tests, installer-wizard tests, legacy/Fedora compatibility tests, and full suite. Deprecated inputs remain only as ignored compatibility inputs with a one-line note. |
| Bluetooth is one hardware-detected option | Done (automated) | The plan only honors Bluetooth when preflight reports hardware; answers and wizard hardware-detection tests pass. |
| Required third-party source approval is explicit | Done (automated) | Arch source gate covers `legacy` and `all`, refuses without a TTY or on decline, and skips an already-installed greeter source. Legacy v4 distinguishes `--approve-source` from `--yes`; focused PTY and CLI tests pass. |
| Curses wizard rendering and fallback | Done (automated) | Fake-curses grids and snapshots at 80x24 and 100x30; ASCII/Unicode/no-color coverage; no-escape checks; title/footer, fit, truncation, narrow-terminal and recovery tests pass. |
| Wizard navigation and flow | Done (automated) | Keyboard selection, help, quit confirmation, resize, full flow, summary consistency, and plan output tests pass. |
| Retired-argument compatibility including builder | Done (automated) | Answer/CLI tests and single-file builder test cover supported legacy inputs and ignored values. |
| Installer 3 audit in CI | Done (automated) | `tools/audit_installer3.py` passes locally and is invoked by `.github/workflows/iarch-checks.yml`. |
| Python suite | Done (automated) | `python -m unittest discover -s tests -p 'test_*.py'`: **3,740 tests, 149 skipped, OK**. Skips are reported by unittest; no live tests were represented as passing. |
| CI shell suites | Done (automated) | `tests/session-install.sh`, `tests/managed-files.sh`, `tests/package-audit.sh`, `tests/test_packages.sh`, `tests/test_iarch_common.sh`, `tests/test_uninstall.sh`: all passed. |
| ShellCheck and Bash syntax | Done (automated) | ShellCheck 0.12.0, `--severity=warning`, all tracked `.sh` files and both suffixless legacy launchers passed; `bash -n` passed on the same shell files. |
| Startup generator | Done (automated) | `python iarch/cli/gen_startup_lua.py --check` passed. |
| Other generated-file checks | Done (automated) | CI commands for notices, icons, UI CSS, branding, shortcuts/keybinds, kitty records, naming, contrast, wallpapers, glass/animation/startup/layer/monitor Lua, Dynamic packs, sounds, Noctalia, Hyprlock, GTK, Kvantum, fontconfig, and theme/game/focus dry runs passed. `toml_set_flag.py --check` returned its expected status 1: the shipped config intentionally omits a per-machine DDC flag. |
| Data/schema, translation, TOML/palette validations | Done (automated) | CI's full data validator: 111 documents validated, 46 schemas checked, 157 JSON files accounted for. Catalogue compilation and TOML/palette checks passed. |
| Installer single-file builder | Done (automated) | `tests.test_installer_modes`: **7/7 passed**, including bundle/help/hash smoke coverage. |
| Diff hygiene | Done (automated) | `git diff --check` passed. |
| Real terminal / real install | UNTESTED-LIVE | Not performed here. See the exact procedures below. |

## Repairs found during completion

- The first current-branch push was rejected because origin already contained the two pushed Installer 3 commits. The work was rebased onto the remote branch and pushed without discarding either prior commit.
- ShellCheck found an unused approval-state variable; the approval flow now checks the recorded state and ShellCheck passes.
- The legacy session shell suite needed explicit `--approve-source` in its noninteractive test setup. The test now supplies that explicit approval rather than bypassing the new source gate.
- The package suite expected `yay --noconfirm`, but the implementation intentionally keeps AUR PKGBUILD review interactive. The assertion was corrected to protect the review prompt.
- The uninstall wrapper overwrote the uninstaller's supported `IARCH_ASSUME_YES=1` environment setting with zero. It now preserves that opt-in unless `--yes` explicitly sets it; the rollback suite passes.
- A startup test still expected a removed Fedora rewrite anchor. It now checks the current Arch NVIDIA anchor and generated Lua parseability.

## UNTESTED-LIVE instructions

These checks must be done on disposable VMs/machines. Do not mark them Done without recording actual environment details and results.

### Local TTY
1. Boot a disposable Arch-compatible VM with a real local virtual console/TTY and snapshot it first.
2. Record the VM, terminal emulator/console, `$TERM`, locale, and dimensions. Run `./install.sh` as the normal user using the supported elevation flow.
3. Exercise welcome/preflight, recommended and custom paths, session/theme choices, back/forward, arrows and `j`/`k`, help, quit prompt both ways, final confirmation, and a resize while the wizard is active.
4. Resize below 60 columns by 20 rows and back above the threshold. Verify the narrow-size message is legible, no screen write escapes the window, and the interface recovers.
5. Confirm no raw `ESC` bytes appear in captured wizard output and record screenshots/transcript plus exact dimensions.

### Serial console
1. Configure a disposable VM's serial console and take a snapshot. Log in through the serial terminal and record emulator, `$TERM`, locale, baud rate, and dimensions.
2. Run `./install.sh` as the normal user. Verify ASCII/no-color rendering, all navigation/help/quit controls, source approval/refusal, and resize behavior if the console supports resizing.
3. Capture the transcript and record what resizing the console can and cannot do. Verify no raw escape sequences or unreadable Unicode glyphs appear.

### tmux
1. In a disposable VM, record tmux version, terminal emulator, `$TERM`, and pane dimensions. Start `tmux` and run `./install.sh` inside the pane.
2. Exercise the same navigation, help, back/forward, quit confirmation, source approval, and final confirmation paths.
3. Resize the pane below 60x20 and then above the threshold. Verify the minimum-size message and redraw, and confirm the screen remains within pane boundaries with no raw escape strings.
4. Save the transcript/screenshots and record exact pane dimensions and tmux version.

### Fedora DNF and hardware
1. Use a disposable Fedora VM snapshot with representative graphics/Bluetooth hardware (or documented passthrough), record Fedora release and hardware identifiers, and run the Fedora installer through its normal supported path.
2. Test preflight, declined and approved repository/source paths, and a real DNF transaction. Confirm no repository is enabled without the stated approval and that refusal leaves packages/configuration unchanged.
3. Verify the Bluetooth option is present only with a detected adapter. Record commands, package transaction output, device state, and recovery/rollback behavior.
4. Keep this result separate from CI tests; automated adapter tests do not prove a real DNF transaction or hardware behavior.
