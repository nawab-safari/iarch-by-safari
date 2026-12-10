# Part INSTALLER progress — a clean, friendly front end that stays safe

Legend: **[x]** built, tested and committed. **UNTESTED-LIVE** needs a real machine (a
compositor, a BlackArch install, a TTY) and is recorded in `docs/UNVERIFIED.md`.

The rule for this part: the wizard may only *collect choices and write a plan*. Every
package transaction, backup, systemd unit and config write stays in `install.sh`'s
existing steps, and every existing safety rule (preflight gate, `lib/packages.sh`,
`--needed`, the manifest, the backups, the display-manager record) is kept as it is.

- [x] **1. Check first.** Preflight runs before any prompt and prints a short status
      table (OK / warning / problem per line: system, package manager, live session,
      graphics, network, free space). Questions come after, and a blocker stops the run
      before one is asked.
- [x] **2. Derivatives.** "Arch-based" is a warning and one question, or
      `--allow-derivative`; real blockers kept (no pacman, `db.lck`, Fedora on the Arch
      installer). Nine fixtures with 26 tests, plus the installer's own tests for the
      four named distributions. **BlackArch's own repository is never written.**
- [x] **3. Live session.** Detect archiso / overlayfs or tmpfs root / `/run/archiso`,
      warn about lost changes, RAM packages and X11-to-Wayland, and offer continue /
      preflight only / cancel. *(the report tells the installer, the installer asks.)*
- [x] **4. Elevation.** No root shell demand: re-exec through sudo after one message,
      keeping `SUDO_USER`. Legacy scripts find the repo root themselves, or are marked
      deprecated with a one-line pointer at `./install.sh`. *(sudo re-exec done;
      `legacy/legacy-install.sh` still resolves `REPO_DIR` from its own path -- the
      self-locating part is checked by `tests/session-install.sh`.)*
- [x] **5. No useless questions.** GPU detected (Intel / AMD / NVIDIA), asked only when
      ambiguous. One preset question first — Recommended / Minimal / Custom — and only
      Custom shows the package menus. *(the NVIDIA question is gone unless the bus has
      two vendors; Recommended asks nothing else, Minimal stops, Custom walks the menus.)*
- [x] **6. New look.** `install_ui.py`, a curses wizard (stdlib only): arrow keys, space
      for checkboxes, progress bar, and the screens Welcome-and-checks, Choose preset,
      Summary and confirm, Progress, Done. It writes a plan file and nothing else. Plain
      text mode for non-terminals and `--yes`; `NO_COLOR`; 80x24; readable without unicode.
      *(57 tests of its own; `install.sh` opens it as part of the Preflight step and
      reads the plan it wrote.)*.
- [x] **7. Honest errors.** A failed step shows what failed, why, what is safe, and the
      exact next command — never only a list of failed steps. *(four lines per failure:
      the step, its own reason, the promise about what was not touched, and `next:`.)*
- [x] **8. Tests and gates.** Fixtures per distribution, live-session detection,
      elevation, the answers file, the plan the wizard writes (not the drawing). Whole
      suite and every repo gate green; no test deleted. *(3392 tests, 215 skipped;
      one test narrowed rather than deleted -- see the report.)*
- [x] **`docs/PART-REPORT-INSTALLER.md`** at the end. *(written; the four live-machine
      claims are `INS-10` to `INS-13`, not closed.)*

## What this part deliberately does not do

Nothing in the wizard replaces a bash step, and nothing in it is allowed to answer a
question whose default is "no". The installer still refuses a piped stdin without
`--yes`, still records every privileged operation in `SECURITY.md`, and still fails
closed rather than guessing.
