# Installer 3 implementation report

**Status: automated suite green; implementation and live validation remain partial.**

| Area | Status | Evidence / remaining work |
|---|---|---|
| Retire third-party app menus and plan keys; preserve detected Bluetooth and explicit consent for a required third-party source | Partial | Deprecated flags are ignored with a one-line note; detected Bluetooth remains a single opt-in; Arch explicitly gates the required AUR greeter and `--yes` does not grant consent. Fedora uses only enabled repos. Review remaining legacy/deprecated surfaces and confirm the final accepted scope. |
| Standard-library curses wizard and accessibility/fallback behavior | Partial | Existing wizard implementation and fake-curses coverage remain. The fake-curses suite passed within the full run; no live TTY, serial-console, or tmux run was performed. |
| Fedora adapter and v5 staged deployment | Partial | Adapter, packaging, paths, prompts, and greeter tests pass. No real Fedora DNF transaction or hardware install was performed. |
| Startup generation and citation checks | Done (automated) | Generator `--check` passed; citation and startup checks passed in the final suite. |
| Full Python unit suite | Done (automated) | `python -m unittest discover -s tests -p 'test_*.py' -v`: **3,723 tests passed, 222 skipped**. |
| Shell syntax | Done (automated) | `bash -n` passed on every tracked `.sh` plus both legacy session launchers without `.sh` suffix. |
| ShellCheck | Done (automated) | ShellCheck 0.12.0, warning severity, all tracked shell files and both suffixless launchers passed. |
| Single-file builder | Done (automated) | `tests.test_installer_modes`: **7 tests passed**, including bundle/help/hash smoke coverage. |
| Commit and push | Done | Commit `7b5ec71` is on `arena/69fce297-iarch-by-safari` and was pushed to `origin`. Remaining feature-scope checkboxes stay unchecked because those items are still partial. |
| Live terminal checks | UNTESTED-LIVE | None performed; use the exact manual steps below. |

## User-run live-terminal steps (not performed here)

- **TTY:** In a disposable VM with a real local TTY, run `./install.sh` as the normal account. Test the wizard from welcome through completion; exercise arrow keys and `j`/`k`, help, back/forward, quit confirmation, resize, and a narrow terminal. Verify the screen remains readable and the wizard emits no raw ANSI escape sequences. Record terminal dimensions and emulator.
- **Serial console:** Configure a disposable VM's serial console, log in there, and launch `./install.sh`. Verify no-color and ASCII fallback, navigation, help, and quit confirmation; resize if the console supports it. Record console type, dimensions, and terminal settings.
- **tmux:** In a disposable VM, start `tmux`, launch `./install.sh`, and exercise navigation, help, quit confirmation, and resizing the pane below and back above the minimum width. Check for screen corruption and raw ANSI escapes; record tmux version and `$TERM`.
