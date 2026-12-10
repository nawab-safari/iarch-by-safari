# Part INSTALLER report — an installer that checks first and asks less

The installer now looks at the machine before it asks a question, asks one question
where it used to ask eight, and — when a step fails — says what failed, why, what is
still safe and the command that retries it. Every claim below is proved by a test that
runs the real script; four are proved by nothing, and they are named in the last section
as `INS-10` to `INS-13`, because nobody has run this on an Arch machine from here.

| Requirement | State | Evidence |
| --- | --- | --- |
| 1. Check first, questions after, a blocker stops the run | Built | `tools/preflight.py`, six status rows, 58 tests |
| 2. Derivatives warn and ask once; real blockers kept | Built | nine fixtures, 26 tests, `--allow-derivative` |
| 3. Live media warns and offers continue / report / cancel | Built | `arch-live.json`, the three-answer prompt |
| 4. No root-shell demand; legacy scripts name their successor | Built | sudo re-exec, `SUDO_USER`, deprecation lines |
| 5. No useless questions | Built | preset question, PCI-bus NVIDIA, three preset tests |
| 6. A curses wizard that only writes a plan | Built | `install_ui.py`, 57 tests of its own |
| 7. Honest failures | Built | four lines per failure, `next_command`, 45 tests |
| 8. Tests and gates | Built | **3,395 tests, OK (215 skipped)** |
| The wizard on a real terminal | **UNTESTED-LIVE** | `INS-12` |
| A whole wizard-driven install | **UNTESTED-LIVE** | `INS-13` |
| A BlackArch run, with `yay` | **UNTESTED-LIVE** | `INS-10`, `INS-11` |

**3,395 tests, OK, 215 skipped.** Part INSTALLER added 127 over the 3,268 it started
from: preflight (32 now, up from 25), the nine distribution fixtures (26), the wizard's
model and drawing (57), the plan the installer reads (28), the `yay` path (8) and one
more sharing test. One test was narrowed rather than deleted, and that is the first item
under *What this part changed about its own tests* below.

---

## The two rules this part is built on

**A plan is data, not a program.** `install_ui.py` collects choices and writes one JSON
file. It runs no `pacman`, no `systemctl`, no `cp`. Every privileged thing still happens
in `install.sh`'s thirty steps, which is why the wizard could be added to an installer
that already had a tested safety story without rewriting any of it. The corollary is the
harder half: because the plan is a file, a person can edit it, so `plan_validate` checks
every name against the lists the installer itself would offer, and a plan naming a
package this installer does not know exits 2 without touching the machine.

**Check before asking.** A question whose answer the machine already knows is a way of
asking the person to guess. The NVIDIA question used to be asked on every run; it is now
asked only when two vendors sit on the PCI bus. The preset question exists because the
old one — *use the default installation options?* — asked a person to predict a default
they had not been shown.

## What each requirement actually produced

**1. The report.** `tools/preflight.py` reads `/etc/os-release`, `pacman -Q`, the mount
table, `/sys/class/drm`, `NetworkManager`, and the free space on `/`, and prints six rows.
Each row is `ok`, `warning` or `problem`, and a `problem` row stops the run — before the
first prompt, so a blocked machine never gets as far as collecting answers it will throw
away. `--preflight-only` prints the same report and exits without root, which is the
command the blocker row names.

**2. Derivatives.** `ID=endeavouros`, `manjaro` or `cachyos` is a `DERIVATIVE`, not a
`BLOCKER`: the run says what is unverified there (service names, a replaced greeter, a
replaced mirrorlist) and asks once, or takes `--allow-derivative`. A machine with no
`pacman`, a held `db.lck`, or Fedora against the Arch installer is still refused. Nine
fixtures — `arch-vanilla`, `arch-live`, `blackarch`, `cachyos`, `endeavouros`, `manjaro`,
`debian`, `fedora`, `blocked-pacman-lock` — are asserted against both the report and the
table `install.sh` prints.

**3. Live media.** archiso and an overlay/tmpfs root are detected; the warning names what
is lost (packages in RAM, X11 to Wayland), and the three answers are continue, preflight
only, cancel — with **cancel as the default**, because the common reason to run this from
an ISO is to find out whether the machine can take it.

**4. Elevation.** `./install.sh` as a normal user prints one line and re-execs through
`sudo -- bash "$0" "$@"`, keeping `SUDO_USER` so the session belongs to the person who
started it. `--preflight-only` still needs neither root nor sudo. The three legacy
scripts each open with a `# DEPRECATED` line pointing at the supported one.

**5. Fewer questions.** One preset question — Recommended, Minimal or Custom. Recommended
installs the set the old default installed, Brave included, and asks nothing after the
preset; Minimal returns before the package menus; Custom walks them and keeps each answer.
A plan answers all of it, and `--answers FILE` answers it without a terminal.

**6. The wizard.** `install_ui.py`, standard library only, five screens, a progress bar
with a collapsible log, `NO_COLOR`, 80x24, and ASCII glyphs on a terminal that cannot
carry `✓`. `--plain` asks the plain questions instead, and `install.sh` falls back to
`--plain` when the wizard cannot open.

**7. Honest failures.** A failed step prints the step, its own reason, what was not
touched, and `next:` — and the four steps whose retry is not a second run say what their
retry actually is (fix the network; `sudo pacman -Syu`; `systemctl status greetd`). The
`wizard_summary` at the end keeps the heading *"These steps did not finish:"* because the
tests assert it: a summary that renamed itself would be a summary nothing checks.

**8. Tests.** Everything above is executed, not read: the plan functions are the shipped
ones, the questionnaire is the shipped one, and the end-to-end path goes through the real
argument parser over a **pty**, because `install.sh` refuses a piped stdin. Only host
facts are stubbed — the uid check, `pacman.conf`, and the three report readers.

## Three bugs this part found in its own work

* **The plan's `audio` key was read into `PLAN_AUDIO` while every reader used
  `PLAN_AUDIO_MODE`.** A plan asking for Dolby would have installed EasyEffects, silently,
  and the test that reads what the run *holds* caught it. The end-to-end `--answers` test
  was written before the fix and failed on it.
* **Recommended still asked which browser**, after the preset screen had just said it
  installs "a browser". It sets Brave now and says so.
* **Minimal fell through into all five package menus.** It returned no extra packages but
  it *asked* — five menus of questions a preset called Minimal had just promised not to
  ask. The package half of the questionnaire is now `ask_package_groups()`, so Minimal can
  return before it. This is the difference the three preset tests exist to hold.

## What this part changed about its own tests

**One assertion was narrowed, and the reason matters.** The startup-Lua test pinned
`install.sh:2182-2184` for the two lines that flip `enable_nvidia_optional`; the anchor is
now `install.sh:2218-2220`. Every citation in the repository moved when the questionnaire
was restructured, and all of them were remapped by finding the line that still carries the
token in `tests/test_citations.py`'s expectation table — never by adding an offset. The
table is the source of truth, so a wrong citation is caught rather than carried.

No test was deleted, and no test was loosened to accommodate a bug: the three preset tests
were added green-on-red (they failed on the shipped code first), and the two bugs they
found are above.

## What this part deliberately did not do

**The wizard does not replace a bash step, and it cannot answer a question whose default is
"no".** The removal prompt still defaults to keeping the packages, live media still
defaults to cancel, and a derivative still asks. The installer still refuses a piped stdin
without `--yes` or `--answers`, and still records every privileged operation in
`SECURITY.md` — including the two this part added: the sudo re-exec and reading a session
user's plan as root.

**`--dry-run` is still not here** (`INS-03`), and `README.md` says so in the terms a reader
needs.

**`fedora_install.sh` did not get the wizard.** It has the same prompt library and its own
preflight, but the plan format, the wizard and the preset question are the Arch installer's
this part; a second implementation would be a second thing to keep true.

## Still open, and why

| Id | The claim | What would close it |
| --- | --- | --- |
| `INS-10` | A BlackArch install, and its package names there | `LIVE-TEST.md` §1b |
| `INS-11` | A `yay` transaction, and `yay` building from the AUR | §1b |
| `INS-12` | The wizard's screens on a real terminal | `LIVE-TEST.md` §1c, first two minutes |
| `INS-13` | A whole wizard-driven install reaching a session | §1c, the whole run |

Each is a machine, not a repository: a TTY that decodes `KEY_UP`, a `yay` that builds, a
BlackArch whose three hundred package names all resolve. `docs/LIVE-TEST.md` §1c is written
so the first two take two minutes and the last one is the install a person was going to run
anyway.

Copyright (C) 2026 Safari — GPL-3.0-or-later
