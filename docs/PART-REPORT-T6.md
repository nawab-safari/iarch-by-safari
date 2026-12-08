# Part 6 report — installer safety and release readiness

Two installers that ask their questions one way, refuse a machine they cannot serve,
and say what they touched. Every claim below is proved by a test that runs the script,
not by reading it — with one exception, stated where it occurs: nobody has run either
installer on a real machine, and that is the acceptance criterion this part cannot meet
from a sandbox.

| Task | State | Evidence |
| --- | --- | --- |
| 1. Reviewed package transactions | Built | `lib/packages.sh`, `tests/test_packages.sh` |
| 2. `preflight.py` before anything privileged | Built | `install.sh` step 1, `tools/preflight.py`, 27 tests |
| 3. One prompt helper, one behaviour | Built | `lib/iarch-common.sh`, 44 tests across three modules |
| 4. `fedora_install.sh` brought up to the same contract | Built | `fedora_install.sh`, `tests/test_fedora_prompts.py` |
| 5. Both installers source one library | Built | `lib/iarch-common.sh`, `tests/test_installer_sharing.py` |
| 6. Ownership narrowed, display manager recorded | Built | `test_installer_wizard.py`, `test_greeter.py` |
| 7. Manifest, uninstall, DDC key | Built | `tests/test_uninstall.py`, `test_toml_set_flag.py` |
| 8. The preflight gate understands Fedora | Built | `tools/preflight.py --target`, 27 tests |
| 9. A stopped run names what it touched | Built | `failed_run_report`, `tests/test_installer_failed_report.py` |
| 10. This report and the version | Done | this file, 0.7.5 |

**3,050 tests, OK, 6 skipped.** Part 6 added 36: 22 in `test_fedora_prompts.py` and
`test_installer_sharing.py` for the prompts, and 14 across the preflight gate and the
wizard reports.

---

## What each task actually produced

**Prompts.** The Fedora installer had nine bare `read -r -p` prompts, each in its own
`while true` loop that printed "Please answer 'y' or 'n'." and asked again. On a closed
stdin `read` returns at once with an empty answer, so an unattended run of that loop is an
infinite loop; and an answer it did not recognise was never the default the prompt had just
advertised. Its reboot loop asked again even after `no`.

`lib/iarch-common.sh` now owns the behaviour: `iarch::ask_default` prints the prompt on
stderr and the answer on stdout, and takes the advertised default at an end of input, an
empty line or `--yes`; `iarch::ask_choice` refuses anything the caller did not offer and
re-asks its own question rather than a bare one. `install.sh` `read_answer` became a
fourteen-line wrapper — it bridges this installer's `ASSUME_YES` to the library in one
place rather than at fourteen call sites — and `fedora_install.sh` lost all nine loops to
the same functions, gaining `--yes`, `--help`, a refusal of unknown arguments and a refusal
to start when stdin is not a terminal.

Six prompts advertise `no`: proceed, optional Flatpaks, gaming, Bluetooth (which enables a
service that outlives the run), backup restore and reboot. `--yes` takes *those* defaults
rather than answering yes, which is the whole difference at the prompt that removes
packages.

**Two bugs found while writing it**, both in the helper rather than in a caller:
`iarch::ask_choice` re-asked with `$1` after its `shift 2`, so a rejected answer got a bare
"Please choose one of"; and the library's `(assumed)` notice went to stderr while the
answer that needed glossing went to stdout, so a wrapper that piped stdout dropped it. The
helper takes the flag word as an argument now, and the log says `--yes`, which is what a
person typed.

**The Fedora gate.** `tools/preflight.py` answered one question — is this vanilla Arch —
and treated everything else as a failed Arch check. That was right with one installer and
wrong with two: a Fedora machine is not a broken Arch, it is a different target. The report
carries `distro_family` derived from `ID` then `ID_LIKE`, and `--target arch|fedora` says
which installer is asking, so the gates are per family and per target. A Fedora machine
asked on behalf of the Arch installer is told to run `fedora_install.sh`, which is the
useful answer. A machine that is neither is a blocker for both, because there is no
installer here for it.

**One library, not two.** `install.sh` and `fedora_install.sh` both source
`lib/iarch-common.sh` and refuse to run without it. `tests/test_installer_sharing.py` runs
an installer copy with the library removed and asserts the refusal, and runs both prompt
paths against a closed pipe and asserts they answer the same way — because they are the
same function.

---

## The bugs this part found in its own work

* `install.sh` printed its messages with the colour variables inside the `printf` format
  string, so a package name containing a percent sign was a formatting error rather than
  text. The three helpers take the text as an argument now.
* `shellcheck` could not see `IARCH_ASSUME_YES` being read, because it is read by a sourced
  file; the export is annotated rather than the warning silenced file-wide.
* The preflight gate's first version made a Debian machine a *warning* for the Arch
  installer, because the derivative rule ran before the neither-family rule. The blocker
  is now decided by family and by target together.
* Every line-number citation in the repository moved, twice. Both remaps were done by
  diffing two revisions and reading the line each citation landed on — never by adding an
  offset — and both times a citation turned out to be wrong before the move, which the
  expectation table in `tests/test_citations.py` then caught.

---

## What this part deliberately did not do

**No installer was run.** There is no package manager, no root and no Fedora machine here.
Every assertion above is about a script that a test executed with a stubbed `pacman`,
`yum`, `reboot` or report — not about an install. The acceptance criterion "a second run
changes nothing" is therefore still open, and `docs/UNVERIFIED.md` says so at `INS-01`.

**The other half of that criterion was met, and it took a correction.** "A failed run
reports exactly what it touched and where the backups are" was previously satisfied by
printing three patterns — the manifest's path, a `<name>.bak.<timestamp>` template, and
`/etc/pacman.conf.bak.<epoch seconds>`. Each was true; none was an answer. Someone reading
that screen is reading it because they cannot guess, so the report now reads the manifest
back for a count and names each backup the run's own timestamp made, and a run that stopped
before deploying says *that* rather than describing a backup it never made. Ten tests run
the extracted functions against a real temporary tree. It is worth being plain that the
version of this report written first called this item done on the strength of the patterns;
it was not done.

**The library's backup and manifest helpers are not adopted by `install.sh` yet.** Only the
prompt is. `install.sh` writes a manifest format that `uninstall.sh` reads, and moving it is
a separate change with its own tests; doing it in the same commit would have made two
unrelated failures look like one.

## Still open in this part

`INS-03` (the display-manager switch, recorded but never observed on a booting machine),
`INS-05` (the PipeWire profile activating — no audio device here), `INS-07` (whether a
greetd session inherits the `PATH` file the installer writes), `INS-08` (uninstall reading
the manifest — proved against a temporary tree, never against a real one) and `TP-19` (a
runtime mechanism for the icon theme). All five are live-system questions, and all five are
listed in [UNVERIFIED.md](UNVERIFIED.md) with the reason each one is still there.
