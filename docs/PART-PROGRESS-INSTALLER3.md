# Installer 3 progress

## Part A — remove third-party software menus
- [x] Remove gaming package menus/lists/keys from installer, wizard, libraries, Fedora mode, answers format, builder inputs and docs. Verified by Installer 3 audit, answer-plan and compatibility tests.
- [x] Remove printer support menu/list/keys. Verified by audit and CLI compatibility tests.
- [x] Remove audio/video players, optional apps, browser selection, EasyEffects/Dolby paths. Verified by wizard scope, installer wizard and static acceptance audit.
- [x] Preserve Bluetooth as a single toggle shown only when hardware is detected. Verified in answer planning and wizard hardware-detection tests.
- [x] Explain and ask once before adding any required third-party source; refuse cleanly without an interactive terminal or on decline; skip approval when the requirement is already satisfied. Legacy v4 separately requires explicit source approval; `--yes` alone does not grant it.
- [x] Accept deprecated flags and answer keys, ignore them with a one-line notice; retain regression coverage, including the single-file installer builder.

## Part B — wizard
- [x] Curses rendering uses curses attributes, not ANSI escape text; fake-screen tests assert no terminal escapes.
- [x] Centered responsive card, title/step indicator/footer, ASCII/Unicode and color/no-color behavior are covered by fake-curses grids and golden screens at 80x24 and 100x30.
- [x] Welcome/checks, setup, session/theme selection, summary, confirmation and progress/recovery surfaces are covered by flow tests.
- [x] Navigation, help, quit confirmation, resize, narrow-terminal message, graceful errors and recovery guidance are covered by fake-curses tests.
- [x] Preserve `--plain`, `--answers`, `--yes`, `--dry-run`; compatibility tests cover answers and deprecated keys.
- [x] Fake-curses tests cover grid output, snapshots, truncation, resize, navigation, narrow terminal and escape safety.
- [x] Plan/answers tests prove removed menu choices are not offered and old keys are accepted and ignored.

## Validation
- [x] CI shell suites: `tests/session-install.sh`, `tests/managed-files.sh`, `tests/package-audit.sh`, `tests/test_packages.sh`, `tests/test_iarch_common.sh`, `tests/test_uninstall.sh` — all passed.
- [x] ShellCheck 0.12.0, `--severity=warning`, all tracked `.sh` files and both suffixless legacy session launchers — passed.
- [x] `bash -n` on all tracked `.sh` files and both suffixless legacy session launchers — passed.
- [x] Full Python suite: **3,740 tests, 149 skipped, OK** using the CI Python dependencies (including `jsonschema`, Pillow, luaparser, Jinja2 and dbus-next).
- [x] Single-file builder tests: **7/7 passed**.
- [x] Installer 3 acceptance audit: `python tools/audit_installer3.py` — passed; wired into `.github/workflows/iarch-checks.yml`.
- [x] CI generated-file and consistency checks: notices, icons, UI CSS, branding, keybinds, kitty records, naming audit, wallpapers, glass/animation/startup/layer-rule/monitor Lua, Dynamic packs, sounds, Noctalia, Hyprlock, GTK, Kvantum, fontconfig, theme dry run, gamemode/focus dry runs — passed. TOML flag check returned its expected status 1 because the shipped profile intentionally leaves the per-machine DDC switch unset.
- [x] Data JSON schema validation, translation catalogue check, TOML/palette checks, contrast gate and workflow's remaining static checks — passed.
- [x] `git diff --check` — passed.
- [x] Commit and push completed on `arena/69fce297-iarch-by-safari`; see the final report for the commit and PR/CI state.

## UNTESTED-LIVE (only remaining validation)
- [ ] Real TTY, serial-console and tmux visual/accessibility runs.
- [ ] Real Fedora DNF transaction and real hardware installation.

Do not claim the live-only items above were tested in CI or in this workspace. Follow the exact procedures in `docs/PART-REPORT-INSTALLER3.md` when testing on disposable machines.
