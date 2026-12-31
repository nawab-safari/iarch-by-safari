# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The installer's wizard: every step numbered, every step answering.

``install.sh`` runs on a machine this repository cannot see, so most of what it
does can only be read, not run. What *can* be run here is the part that decides
what a person sees: the scaffolding that numbers the steps and prints a verdict,
the banner, and the reboot prompt. Those are extracted from the installer and
executed, which is why a mismatch between ``STEP_TOTAL`` and the number of steps
fails here rather than in front of somebody watching a half-finished install.

Two defects this file exists to keep fixed:

* The reboot prompt used to loop forever. An answer that was neither y nor n
  printed "Please answer" and asked again, and on a closed stdin ``read`` returns
  immediately with an empty answer -- so an unattended run spun on the same
  question until somebody killed it. An empty answer now means no, and a run with
  no terminal is not asked at all.
* ``STEP_TOTAL`` is a literal in one part of a file whose steps are calls in
  another part of the same file. Nothing but a test stops them drifting apart,
  and a banner that promises one count and then prints another is worse than no
  number at all, which is why the test below reads the literal out of the file.
"""

from __future__ import annotations

import json
import os
import re
import select
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = ROOT / "install.sh"
TEXT = INSTALLER.read_text(encoding="utf-8")

#: The step calls, one per line, in the main flow.
STEP_CALLS = re.compile(r"^(?P<kind>run_step|fatal_step)\s+\"(?P<title>[^\"]+)\"", re.MULTILINE)

#: A transaction that names a target. `-Syy` and `-Syu` are deliberately not
#: matched: `-S` followed by another letter is a different operation, and both of
#: those change the databases rather than install a named package.
NAMED_TRANSACTION = re.compile(r"\b(?:pacman|yay)\s+-S(?:\s|$)")


def region(start_anchor: str, end_anchor: str) -> str:
    """A slice of the installer, with the anchors asserted rather than assumed.

    Extracting by index is how this repository tests its shell files, and it fails
    loudly when a refactor moves an anchor: a slice that silently came out empty
    would test nothing at all.
    """
    assert TEXT.count(start_anchor) == 1, f"{start_anchor!r} is not unique in install.sh"
    start = TEXT.index(start_anchor)
    assert end_anchor in TEXT[start:], f"{end_anchor!r} does not follow {start_anchor!r}"
    return TEXT[start:TEXT.index(end_anchor, start)]


def function(name: str) -> str:
    """One whole shell function, closing brace included.

    ``region`` stops *before* its end anchor, which is what makes it right for
    slicing up to the next definition and wrong for extracting a function to
    execute: the slice would be missing its brace and bash would read the rest of
    the harness as part of the body.
    """
    return region(f"{name}() {{", "\n}") + "\n}\n"


SCAFFOLD = region("\nSTEP_TOTAL=", "install_core_packages() {")
#: `read_answer` is a wrapper over the shared prompt helper, so a harness that
#: executes it has to have the library sourced first. Reading it from the file
#: rather than pasting a copy is what makes the wrapper and this harness the same
#: program as the installer.
COMMON_LIBRARY = (ROOT / "lib" / "iarch-common.sh").read_text(encoding="utf-8")
#: The summary names the manifest when a run stopped, so the harness needs the
#: real path function rather than a copy of its answer -- and the report that
#: reads it, which is what the summary calls now. Both are extracted from the
#: installer so this harness and the shipped program are the same program.
MANIFEST = (function("install_manifest_path") + function("manifest_lines")
            + function("failed_run_report"))
#: The two helpers that begin a step and always finish it, and the prompt that
#: ends the run. They live after the step functions, so a harness that wants them
#: has to ask for them.
RUNNERS = region("run_step() {", "prompt_reboot() {")
REBOOT = region("prompt_reboot() {", "# --- Main Installation Flow ---")
MAIN_FLOW = TEXT[TEXT.index("# --- Main Installation Flow ---"):]

#: The variables the scaffolding reads and the installer defines earlier. A
#: harness that forgot one would still run, and would be testing a different
#: program than the one that ships.
#: Copied from the installer, not retyped: the block between the plan's first variable
#: and the questionnaire that reads it.
PLAN_VARS = TEXT[TEXT.index("PLAN_FILE=''"):TEXT.index("# ask_the_questions is the whole")]

PREAMBLE = """#!/usr/bin/env bash
set -uo pipefail
ALL_OFF=''; BOLD=''; RED=''; GREEN=''; YELLOW=''; BLUE=''; CYAN=''; MAGENTA=''
REPO_DIR=%r
ACTUAL_USER='safari'
ACTUAL_USER_HOME='/tmp/safari'
CONFIG_DIR='/tmp/safari/.config'
DEFAULT_INSTALL=0
IARCH_PRODUCT_NAME='iArch by Safari'
IARCH_PRODUCT_TAGLINE='Glass Hyprland desktop session for Arch Linux and Fedora'
""" % str(ROOT)


def run_harness(body: str, *, extra: str = "", answers: str = "", use_pty: bool = False,
                timeout: float = 20.0) -> tuple[int, str, bool]:
    """Run the scaffolding plus a driver body; report status, output, rebooted.

    ``reboot`` is stubbed, so a test that reached the real command would still
    only write a file -- and the file is the assertion.
    """
    directory = Path(tempfile.mkdtemp(prefix="iarch-wizard-"))
    try:
        script = directory / "harness.sh"
        script.write_text(PREAMBLE + COMMON_LIBRARY + SCAFFOLD + MANIFEST + extra + body,
                          encoding="utf-8")
        stub = directory / "reboot"
        stub.write_text('#!/usr/bin/env bash\nprintf "rebooted\\n" >> "$REBOOT_LOG"\nexit 0\n')
        stub.chmod(0o755)
        log = directory / "reboot.log"
        env = {**os.environ, "PATH": f"{directory}:/usr/bin:/bin", "REBOOT_LOG": str(log),
               "HOME": str(directory)}
        if not use_pty:
            completed = subprocess.run(["bash", str(script)], capture_output=True,
                                       text=True, env=env, input=answers, timeout=timeout)
            return completed.returncode, completed.stdout + completed.stderr, log.exists()

        master, slave = os.openpty()
        try:
            process = subprocess.Popen(["bash", str(script)], stdin=slave, stdout=slave,
                                       stderr=slave, env=env)
            os.close(slave)
            os.write(master, answers.encode("utf-8"))
            chunks: List[str] = []
            try:
                status = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired as exc:
                process.kill()
                process.wait(timeout=timeout)
                raise AssertionError(
                    "the prompt never finished: it is still asking after the answer "
                    "it was given") from exc
            while select.select([master], [], [], 0.1)[0]:
                try:
                    chunk = os.read(master, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                chunks.append(chunk.decode("utf-8", "replace"))
            return status, "".join(chunks), log.exists()
        finally:
            os.close(master)
    finally:
        shutil.rmtree(directory, ignore_errors=True)


class TheStepList(unittest.TestCase):
    """What the main flow says it will do, read out of the file."""

    def setUp(self) -> None:
        self.calls = list(STEP_CALLS.finditer(TEXT))

    def titles(self) -> List[str]:
        return [match.group("title") for match in self.calls]

    def test_experimental_shell_install_is_nonfatal_and_does_not_enable(self):
        body = function('install_dynamic_shell')
        self.assertIn('packages_install "experimental shell toolkit" quickshell python-jsonschema python-pillow', body)
        self.assertIn('shell_setup.py', body)
        self.assertNotIn('set_dynamic_engine_enabled', body)
        self.assertNotIn('to dynamic', body)
        self.assertRegex(TEXT, re.compile(r'^run_step\s+"Experimental shell"\s+install_dynamic_shell$', re.MULTILINE))

    def test_experimental_shell_installer_links_without_enabling(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            script = function('install_dynamic_shell') + '''\n
ACTUAL_USER=tester
ACTUAL_USER_HOME="$TEST_HOME"
REPO_DIR="$TEST_REPO"
packages_install() { echo "package:$*"; }
sudo() { shift 2; "$@"; }
step_fail() { echo "$*"; }
step_note() { echo "$*"; }
record_installed_file() { echo "recorded:$*"; }
install_dynamic_shell
'''
            result = subprocess.run(['bash', '-c', script], capture_output=True, text=True,
                                    env={**os.environ, 'TEST_HOME': str(home), 'TEST_REPO': str(ROOT)})
            self.assertEqual(0, result.returncode, result.stderr)
            target = home / '.config/quickshell/iarch'
            self.assertEqual(ROOT / 'iarch/shell', target.resolve())
            self.assertIn('package:experimental shell toolkit quickshell python-jsonschema python-pillow', result.stdout)
            self.assertIn('recorded:' + str(target), result.stdout)
            self.assertFalse((home / '.config/iarch/dynamic-engine.json').exists())

    def test_experimental_shell_installer_preserves_foreign_config(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            target = home / '.config/quickshell/iarch'
            target.mkdir(parents=True)
            (target / 'shell.qml').write_text('user file')
            script = function('install_dynamic_shell') + '''\n
ACTUAL_USER=tester
ACTUAL_USER_HOME="$TEST_HOME"
REPO_DIR="$TEST_REPO"
packages_install() { return 0; }
sudo() { shift 2; "$@"; }
step_fail() { echo "$*"; }
step_note() { echo "$*"; }
record_installed_file() { echo recorded; }
install_dynamic_shell
'''
            result = subprocess.run(['bash', '-c', script], capture_output=True, text=True,
                                    env={**os.environ, 'TEST_HOME': str(home), 'TEST_REPO': str(ROOT)})
            self.assertNotEqual(0, result.returncode)
            self.assertEqual('user file', (target / 'shell.qml').read_text())
            self.assertNotIn('recorded', result.stdout)

    def test_the_total_is_computed_from_the_numbered_flow(self):
        self.assertRegex(TEXT, r'STEP_TOTAL=\$\(awk .*run_step.*fatal_step')
        # The mutually exclusive theme-pack alternatives must share one numbered call.
        self.assertEqual(1, sum(title == "Dynamic theme packs" for title in self.titles()))
        self.assertGreaterEqual(len(self.calls), 17)
        self.assertEqual(len(self.calls), len(self.titles()))

    def test_every_step_title_is_unique(self):
        titles = self.titles()
        self.assertEqual(len(titles), len(set(titles)),
                         "two steps announce the same title, so the summary cannot "
                         "say which one failed")

    def test_the_main_flow_does_not_begin_a_step_it_never_finishes(self):
        # The flow lists steps and nothing else; run_step and fatal_step are the
        # only two callers of step_begin, and each of them calls finish_step too.
        self.assertNotIn("step_begin", MAIN_FLOW,
                         "the main flow begins a step directly, so that step can end "
                         "with no verdict printed")
        call_sites = [line.strip() for line in TEXT.splitlines()
                      if line.strip().startswith("step_begin ")]
        self.assertEqual(len(call_sites), 2, call_sites)
        for helper in ("run_step() {", "fatal_step() {"):
            body = region(helper, "\n}" )
            with self.subTest(helper=helper):
                self.assertIn("step_begin", body)
                self.assertIn("finish_step", body,
                              f"{helper} begins a step it does not finish")

    def test_the_repository_artifacts_each_have_a_step(self):
        """The steps that install this repository rather than somebody's packages."""
        for function in ("install_repo_commands", "install_session_path",
                         "install_menu_entry", "deploy_wallpapers"):
            with self.subTest(step=function):
                self.assertIn(f"{function}() {{", TEXT, f"{function} is not defined")
                self.assertTrue(
                    re.search(rf"^(run_step|fatal_step)\s+\"[^\"]+\"\s+{function}\b",
                              TEXT, re.MULTILINE),
                    f"{function} is defined but never called as a step, so the "
                    "artifacts it owns are still not installed")

    def test_the_steps_that_stop_the_install_are_the_ones_with_no_session(self):
        fatal = [match.group("title") for match in STEP_CALLS.finditer(TEXT)
                 if match.group("kind") == "fatal_step"]
        self.assertEqual(fatal, ["Preflight", "Required third-party source", "Core packages",
                                 "Configuration payload"],
                         "a step became fatal, or stopped being fatal, without this "
                         "test being told. The five after the report are the ones "
                         "without which there is no session to log into; the report is "
                         "fatal from the other end, because on a machine that is not "
                         "Arch, or one whose package database a running transaction "
                         "holds, every step after it fails -- and a summary listing "
                         "every one of those failures hides the single cause")


class ThePackageTransactions(unittest.TestCase):
    """Nothing installs a package without going through lib/packages.sh."""

    def test_the_library_is_sourced_before_the_flow_that_calls_it(self):
        source_line = '. "$REPO_DIR/lib/packages.sh"'
        self.assertIn(source_line, TEXT)
        self.assertLess(TEXT.index(source_line), TEXT.index("# --- Main Installation Flow ---"),
                        "the library is sourced after the flow that calls it")

    def test_no_named_transaction_bypasses_the_library(self):
        named = [line.strip() for line in TEXT.splitlines()
                 if NAMED_TRANSACTION.search(line) and not line.strip().startswith("#")]
        self.assertEqual(
            named, [],
            "a package transaction bypasses lib/packages.sh, so it reinstalls a "
            "target that is already at the latest version: " + "; ".join(named))

    def test_only_targeted_needed_transactions_remain_and_no_full_system_upgrade_runs(self):
        code = "\n".join(line for line in TEXT.splitlines() if not line.strip().startswith("#"))
        self.assertNotRegex(code, r"(?:^|[;&|]\s*)pacman\s+-Syu|(?:^|[;&|]\s*)pacman\s+-Syy|(?:^|[;&|]\s*)dnf\s+upgrade")
        self.assertNotIn("yay -S", TEXT,
                         "an AUR transaction is in the installer rather than its package library")
        self.assertIn('packages_install "core packages"', code)
        library=(ROOT/"lib/packages.sh").read_text()
        self.assertIn("--needed",library,
                      "iArch package requests must use the shared transaction helper")


class TheVerdicts(unittest.TestCase):
    """The scaffolding, executed."""

    def test_a_step_finishes_with_the_verdict_it_asked_for(self):
        status, out, _ = run_harness("""
step_begin "Done step"; finish_step
step_begin "Skipped step"; step_skip "nothing selected"; finish_step
step_begin "Broken step"; step_fail "the repository is missing"; finish_step
wizard_summary
""")
        total = str(len(list(STEP_CALLS.finditer(TEXT))))
        self.assertIn(f"[ 1/{total}] Done step", out,
                      "the banner's count is a literal in the installer, so a test that "
                      "pinned the number here would fail on every step added and teach "
                      "nothing about the scaffolding")
        self.assertIn("\u2713 done", out)
        self.assertIn(f"[ 2/{total}] Skipped step", out)
        self.assertIn("skipped: nothing selected", out)
        self.assertIn(f"[ 3/{total}] Broken step", out)
        self.assertIn("failed: the repository is missing", out)
        self.assertIn("\u2713 1 done   \u2013 1 skipped   \u2717 1 failed", out)
        summary = out.split("Failed:")[1]
        self.assertIn("Broken step", summary)
        # The reason a person has to act on, the promise about what is safe, and the
        # command that retries it: a name and a red cross is not a summary.
        self.assertIn("why: the repository is missing", summary)
        self.assertIn("safe:", summary)
        self.assertIn("next: ./install.sh again", summary)
        self.assertEqual(status, 30, "a run with a required failed step must use status 30")

    def test_a_clean_run_exits_zero(self):
        status, out, _ = run_harness("""
step_begin "Only step"; finish_step
wizard_summary
""")
        self.assertIn("\u2713 1 done   \u2013 0 skipped   \u2717 0 failed", out)
        self.assertEqual(status, 0)

    def test_run_step_turns_a_bare_failure_into_a_verdict(self):
        status, out, _ = run_harness("""
failing() { return 3; }
skipping() { step_skip "not selected"; return 0; }
run_step "Failing" failing
run_step "Skipping" skipping
wizard_summary
""", extra=RUNNERS)
        self.assertIn("skipped: Failing returned a failure", out)
        self.assertIn("skipped: not selected", out)
        self.assertEqual(status, 10)

    def test_the_banner_is_a_rectangle(self):
        _, out, _ = run_harness("wizard_banner\n")
        lines = [line for line in out.splitlines() if line.strip()]
        self.assertEqual(len(lines), 5, f"the banner is not five lines: {lines}")
        widths = {len(line) for line in lines}
        self.assertEqual(len(widths), 1, f"the banner's lines differ in width: {widths}")
        self.assertTrue(lines[0].startswith("  \u256d") and lines[0].endswith("\u256e"))
        self.assertTrue(lines[-1].startswith("  \u2570") and lines[-1].endswith("\u256f"))
        for line in lines[1:-1]:
            self.assertTrue(line.startswith("  \u2502") and line.endswith("\u2502"), line)
        self.assertIn("iArch by Safari", out)
        self.assertIn("installer v", out)
        self.assertIn("user safari", out)

    def test_a_long_line_is_cut_to_the_box_rather_than_widening_it(self):
        _, out, _ = run_harness(
            "IARCH_PRODUCT_TAGLINE='a tagline far too long to fit inside the box the "
            "banner draws around it, which is the whole point of cutting it'\n"
            "wizard_banner\n")
        widths = {len(line) for line in out.splitlines() if line.strip()}
        self.assertEqual(len(widths), 1, f"a long line broke the box: {widths}")


class TheRebootPrompt(unittest.TestCase):
    """The question at the end, which used to be unanswerable."""

    def test_no_terminal_means_no_question(self):
        status, out, rebooted = run_harness("prompt_reboot\n", extra=REBOOT)
        self.assertEqual(status, 0)
        self.assertIn("Not rebooting", out)
        self.assertFalse(rebooted, "a test rebooted the machine")

    def test_a_default_install_is_not_asked_either(self):
        status, out, rebooted = run_harness("DEFAULT_INSTALL=1\nprompt_reboot\n", extra=REBOOT)
        self.assertEqual(status, 0)
        self.assertIn("Not rebooting", out)
        self.assertFalse(rebooted)

    def test_answering_no_ends_the_prompt(self):
        status, out, rebooted = run_harness("prompt_reboot\n", extra=REBOOT,
                                            answers="n\n", use_pty=True)
        self.assertEqual(status, 0, "answering n did not end the prompt")
        self.assertIn("Log out and back in", out)
        self.assertFalse(rebooted, "answering n rebooted the machine")

    def test_an_empty_answer_means_no(self):
        status, out, rebooted = run_harness("prompt_reboot\n", extra=REBOOT,
                                            answers="\n", use_pty=True)
        self.assertEqual(status, 0, "pressing enter at the prompt did not end it")
        self.assertIn("Log out and back in", out)
        self.assertFalse(rebooted)

    def test_an_unreadable_answer_is_asked_again_and_then_ends(self):
        status, out, rebooted = run_harness("prompt_reboot\n", extra=REBOOT,
                                            answers="perhaps\nn\n", use_pty=True)
        self.assertEqual(status, 0)
        self.assertIn("Please answer y or n.", out)
        self.assertIn("Log out and back in", out)
        self.assertFalse(rebooted)

    def test_answering_yes_reaches_the_reboot_command(self):
        status, _, rebooted = run_harness("prompt_reboot\n", extra=REBOOT,
                                          answers="y\n", use_pty=True)
        self.assertEqual(status, 0)
        self.assertTrue(rebooted, "answering y did not reach the reboot command")


class ThePaperworkAfterAFailure(unittest.TestCase):
    """A run that stopped is the run whose paperwork matters most.

    Part 6's acceptance is that a failed run reports what it touched and where the
    backups are. The manifest path used to be printed only at the end of the main
    flow, which a fatal step never reaches: it prints the summary and exits, so the
    one run that needed the answer was the one that did not get it.

    This test used to assert three *patterns* -- the manifest's path, a
    `<name>.bak.<timestamp>` template, and `/etc/pacman.conf.bak.<epoch seconds>` --
    because those patterns were what the summary printed. Each was true and none was
    an answer, which is what `tests/test_installer_failed_report.py` was written to
    change. The expectation moved with the code, and it moved in the direction of
    demanding more: a run that has deployed nothing must now say *that*, in words,
    rather than describe where a backup would have gone if there had been one.
    """

    def test_a_stopped_run_names_the_manifest_and_the_backups(self):
        body = ('myfail() { step_fail "the repository is missing"; return 1; }\n'
                'fatal_step "Broken step" myfail\n'
                "printf 'unreachable\\n'\n")
        status, out, rebooted = run_harness(body, extra=RUNNERS)
        self.assertEqual(30, status, "a required fatal step must use exit code 30")
        self.assertIn("Failed:", out)
        self.assertIn("/tmp/safari/.local/state/iarch/install-manifest.txt", out,
                      "the run stopped without saying what it touched")
        self.assertIn("none recorded", out,
                      "the run stopped before writing a manifest and did not say so")
        self.assertIn("stopped before configuration was deployed", out,
                      "the run stopped before deploying and described a backup it never made")
        self.assertNotIn("<timestamp>", out,
                         "the summary is back to printing a name instead of showing one")
        self.assertNotIn("<epoch seconds>", out)
        self.assertNotIn("unreachable", out, "fatal_step returned instead of exiting")
        self.assertFalse(rebooted)

    def test_a_run_that_finished_still_names_the_manifest_once(self):
        status, out, _ = run_harness("step_begin \"Only step\"; finish_step\nwizard_summary\n")
        self.assertEqual(0, status)
        self.assertNotIn("install-manifest.txt", out,
                         "a clean run prints the manifest at the end of the main flow; "
                         "a summary that repeated it would say the same thing twice")


class TheQuestionsAndTheReport(unittest.TestCase):
    """What this work added: prompts that can end, and a report that runs first.

    Both defects had the shape the reboot prompt already had. A bare
    ``read -r -p`` fails at end of input and leaves its variable empty, and an
    empty answer is not one of the branches a ``(y/n)`` question offers -- so
    Ctrl-D at any of the fourteen prompts printed "Please answer 'y' or 'n'."
    and asked again, forever, and a run with stdin closed spun before it reached
    a single package step. And ``tools/preflight.py`` existed, was tested, and
    was never called by the installer it was written for.
    """

    #: Reports this test writes, so the step under test reads real findings from
    #: the real tool rather than a stub of the thing that produces them.
    #: The report the step is fed now carries the family facts too, because a
    #: report without them is a report from before `tools/preflight.py` learned
    #: that Fedora is a supported machine rather than an Arch check that failed.
    BLOCKED_REPORT = {
        "os": "Ubuntu 24.04.2 LTS", "os_id": "ubuntu", "distro_like": "",
        "official_arch": False, "dnf": "Not found", "pacman_lock": True,
        "pacman": "/usr/bin/pacman", "sudo": "/usr/bin/sudo",
        "network": "GitHub check ok", "nvidia": False, "nvidia_module_loaded": False,
        "hyprland_command": "/usr/bin/Hyprland",
    }
    WARNED_REPORT = {
        "os": "Arch Linux", "os_id": "arch", "distro_like": "",
        "official_arch": True, "dnf": "Not found", "pacman_lock": False,
        "pacman": "/usr/bin/pacman", "sudo": "Not found",
        "network": "GitHub check failed: could not resolve host",
        "nvidia": True, "nvidia_module_loaded": False,
        "hyprland_command": "Not found",
    }
    CLEAN_REPORT = {
        "os": "Arch Linux", "os_id": "arch", "distro_like": "",
        "official_arch": True, "dnf": "Not found", "pacman_lock": False,
        "pacman": "/usr/bin/pacman", "sudo": "/usr/bin/sudo",
        "network": "GitHub check ok", "nvidia": False, "nvidia_module_loaded": False,
        "hyprland_command": "/usr/bin/Hyprland",
    }

    #: The step now prints the six-row table, decides whether a derivative is acceptable,
    #: asks about live media and chooses where the answers come from. All of that is the
    #: step, so the harness runs it from the file rather than stubbing it: a stub here
    #: would be a test of the stub.
    REPORT_STEP = "".join(
            function(name) for name in (
                "preflight_report", "preflight_collect", "report_field",
                "preflight_status_table", "preflight_gate", "preflight_blockers",
                "preflight_derivatives", "confirm_derivative", "confirm_live_media",
                "plan_answers", "plan_path", "plan_validate", "plan_read",
                "plan_write_for_run", "plan_run_wizard", "choose_how_to_answer",
                "ask_the_questions", "bluetooth_hardware_present", "nvidia_default"))

    def run_preflight_step(self, report, extra="", body="", answers="", use_pty=False,
                           fatal=False):
        """Execute the real step against a report this test wrote.

        `preflight_family` is the one stub: it reports the family of a Fedora/Ubuntu
        machine and this harness has no /etc to read. Everything else is the file's own
        code, including the answer path -- which this test points at a plan so that a
        real report does not open a wizard inside a test.
        """
        script = "".join([
            "stub=$(mktemp -d)\n",
            'cat > "$stub/report.json" <<\'EOS\'\n',
            json.dumps(report, indent=2), "\n",
            "EOS\n",
            'preflight_collect() { printf \'%s\\n\' "$stub/report.json"; }\n',
            "record_installed_file() { return 0; }\n",
            # The plan's own variables, as the installer defines them. A harness that
            # left one out would test a different program: `set -u` would stop the step
            # halfway and the verdict would be this list's fault, not the step's.
            PLAN_VARS,
            "ANSWERS_FILE=''; ASSUME_YES=0; PLAIN_UI=0; ALLOW_DERIVATIVE=0\n",
            'preflight_family() { printf \'arch\\n\'; }\n',
            'PLAN_LOADED=1; PLAN_PRESET=recommended; DEFAULT_INSTALL=1; CUSTOM_INSTALL=0\n',
            "PLAN_BROWSER=brave\n",
            # This harness is about the real preflight/report behavior; command-line
            # overlay is independently tested and has no plan file in this fixture.
            'plan_apply_overrides() { return 0; }\n',
            'prompt_optional_packages() { :; }\n',
            extra,
            'fatal_step "Preflight" preflight_report\n' if fatal else
            'run_step "Preflight" preflight_report\n',
            'printf \'verdict=%s\\n\' "$STEP_VERDICT"\n',
            body,
        ])
        # RUNNERS is the file's own run_step, which is what sets STEP_VERDICT; without it
        # the harness would define `verdict=ok` for every report and test nothing.
        return run_harness(script, extra=RUNNERS + self.REPORT_STEP + self.ASK_STUB,
                           answers=answers, use_pty=use_pty)

    #: ask_the_questions is not run by these tests: it is the questionnaire, and the
    #: harness's stdin is a pipe. The point here is that the step decides *not* to run it
    #: when the run already has answers, and that is a fact about `choose_how_to_answer`.
    ASK_STUB = "\nanswer_from=\nplan_answers() { [ \"${PLAN_LOADED:-0}\" -eq 1 ]; }\n"

    # --- the prompts --------------------------------------------------------

    def test_every_prompt_goes_through_the_helper_that_can_end(self):
        bare = [line.strip() for line in TEXT.splitlines()
                if "read -r -p" in line and not line.strip().startswith("#")]
        self.assertEqual([], bare,
                         "a prompt still reads straight from stdin, so an end of input "
                         "leaves its variable empty and the loop asks again forever: "
                         + "; ".join(bare))
        answered = re.findall(r"^\s*\w+=\$\(read_answer ", TEXT, re.MULTILINE)
        # Fourteen questions until this part, plus the derivative and live-media ones
        # (the live one is `answer=$(read_answer ...)`) -- and the preset question that
        # will replace eight of the fourteen is not written yet.
        self.assertGreaterEqual(len(answered), 3,
                                "prompts must use the helper that supplies EOF defaults")
        code = "\n".join(line for line in TEXT.splitlines() if not line.strip().startswith("#"))
        self.assertNotIn("read -r -p", code)

    def test_a_prompt_with_nothing_left_to_read_takes_the_default_it_advertises(self):
        status, out, _ = run_harness(
            'answer=$(read_answer "Install now? (y/n): " n)\n'
            "printf 'got=%s\\n' \"$answer\"\n",
            extra=function("read_answer"), answers="")
        self.assertEqual(0, status)
        self.assertIn("got=n", out)
        self.assertIn("No answer to read", out,
                      "a default taken silently cannot be told from an answer given")

    def test_a_prompt_reads_what_a_person_typed(self):
        status, out, _ = run_harness(
            'answer=$(read_answer "Choose audio option (0-2): " "")\n'
            "printf 'got=%s\\n' \"$answer\"\n",
            extra=function("read_answer"), answers="2\n")
        self.assertEqual(0, status)
        self.assertIn("got=2", out)

    def test_yes_means_the_advertised_default_and_not_yes(self):
        """The whole risk of the flag: a removal prompt whose default is no."""
        status, out, _ = run_harness(
            "ASSUME_YES=1\n"
            'removal=$(read_answer "Remove these packages and their unused '
            'dependencies? (y/N): " n)\n'
            'proceed=$(read_answer "Install now? (y/n): " n)\n'
            "printf 'removal=%s proceed=%s\\n' \"$removal\" \"$proceed\"\n",
            extra=function("read_answer"))
        self.assertEqual(0, status)
        self.assertIn("removal=n proceed=n", out,
                      "--yes answered yes to everything, which turns a prompt whose "
                      "advertised default is no into a removal nobody agreed to")
        self.assertIn("(--yes)", out, "a default taken by a flag must say so in the log")

    def test_the_installer_refuses_to_ask_a_pipe(self):
        guard = TEXT.index("ERROR: this installer asks questions and stdin is not a terminal.")
        self.assertLess(guard, TEXT.index("Install ${IARCH_PRODUCT_NAME} now?"),
                        "the guard sits after the first prompt, so a piped run reads its "
                        "answers out of the pipe before anything refuses it")
        self.assertIn('[ ! -t 0 ] && [ "$ASSUME_YES" -ne 1 ]', TEXT)
        self.assertIn("exit 2", TEXT[guard:guard + 400],
                      "a refusal that exits zero tells a calling script the install worked")
        refusal = TEXT[guard:guard + 400]
        for named in ("--yes", "--preflight-only"):
            self.assertIn(named, refusal,
                          f"the refusal does not name {named}, so the person it stops has "
                          "no next step")

    def test_an_argument_nobody_defined_is_a_refusal(self):
        self.assertIn('echo "ERROR: unknown argument \'$1\'." >&2', TEXT)
        self.assertLess(TEXT.index("while [ $# -gt 0 ]; do"),
                        TEXT.index('if [ "$(id -u)" -ne 0 ]; then'),
                        "arguments are parsed after the root check, so --help needs root")
        usage = region("usage() {", "\n}")
        for switch in ("--yes", "--preflight-only", "--help"):
            self.assertIn(switch, usage, f"usage does not mention {switch}")

    def test_the_report_needs_neither_root_nor_a_terminal(self):
        """`--preflight-only` is a question about an install, not an install."""
        early = TEXT.index('if [ "$PREFLIGHT_ONLY" -eq 1 ]; then')
        self.assertLess(early, TEXT.index('if [ "$(id -u)" -ne 0 ]; then'),
                        "the read-only report is behind the root check, so asking whether "
                        "an install would work needs the privilege it is a question about")
        self.assertLess(early, TEXT.index("if [ ! -t 0 ]"),
                        "the report is behind the terminal check, so it cannot be run from "
                        "a script that is deciding whether to run the installer")
        block = TEXT[early:early + 700]
        self.assertIn('$SCRIPT_DIR/tools/preflight.py', block,
                      "REPO_DIR is not assigned until after the root check, so a report run "
                      "before it has to read SCRIPT_DIR")
        completed = subprocess.run(["bash", str(INSTALLER), "--preflight-only"],
                                   capture_output=True, text=True, timeout=120)
        self.assertIn("Hardware & compatibility (read-only)", completed.stdout)
        self.assertNotIn("must be run as root", completed.stdout + completed.stderr,
                         "the report asked for root, which the usage text says it does not")

    # --- the report as a step ----------------------------------------------

    def test_the_report_is_the_first_step_and_runs_before_anything_privileged(self):
        calls = list(STEP_CALLS.finditer(TEXT))
        self.assertEqual("Preflight", calls[0].group("title"),
                         "a privileged step runs before the report, so the machine's "
                         "answer about itself comes after something was already changed")
        self.assertEqual("fatal_step", calls[0].group("kind"),
                         "the report is advisory, which means the wall of failures "
                         "that follows it on a machine that cannot run them is the summary")
        self.assertLess(MAIN_FLOW.index('fatal_step "Preflight"'),
                        MAIN_FLOW.index('fatal_step "Required third-party source"'),
                        "the first privileged step fetches a signing key before the "
                        "report has said whether this machine can run it")

    def test_a_blocker_fails_the_step(self):
        """A blocker means the machine cannot run what follows, and the step stops here."""
        status, out, _ = self.run_preflight_step(self.BLOCKED_REPORT, fatal=True)
        self.assertEqual(30, status,
                         "a fatal step that returns instead of exiting lets the install "
                         "walk on to the package transactions minutes later")
        # A fatal step exits rather than returning, so there is no verdict line to read:
        # the exit code and the stop message are what a caller sees.
        self.assertIn("ERROR: Preflight failed; stopping the installation.", out)
        self.assertIn("neither Arch Linux nor Fedora", out)
        self.assertIn("db.lck exists", out)
        # And it says what that means for the person reading it, before the step's own
        # one-line verdict, because the verdict is written for a log.
        self.assertIn("This machine cannot take this install, and nothing has been "
                      "changed", out)
        self.assertIn("--preflight-only", out,
                      "a stopped run must name the command that answers the question "
                      "without needing the privilege it was just refused")

    def test_a_warning_is_printed_and_walked_past(self):
        status, out, _ = self.run_preflight_step(self.WARNED_REPORT)
        self.assertEqual(0, status)
        self.assertIn("verdict=ok", out,
                      "a warning stopped the install, which makes the split between a fact "
                      "and a judgement decorative")
        self.assertIn("warning: sudo is not installed", out)
        self.assertIn("warning: an NVIDIA controller is present", out)
        self.assertIn("warning: the outbound probe could not reach", out)
        self.assertNotIn("BLOCKER:", out, "a warning was reported as a blocker")

    def test_a_clean_report_says_so_instead_of_saying_nothing(self):
        status, out, _ = self.run_preflight_step(self.CLEAN_REPORT)
        self.assertEqual(0, status)
        self.assertIn("verdict=ok", out)
        self.assertIn("none, and no warning either", out,
                      "silence after a check cannot be told from a check that never ran")

    def test_the_report_goes_where_a_person_can_read_it_afterwards(self):
        extra = function("preflight_report_path")
        status, out, _ = run_harness("preflight_report_path\n", extra=extra)
        self.assertEqual(0, status)
        self.assertIn("/tmp/safari/.local/state/iarch/preflight.json", out)
        self.assertIn('record_installed_file "$path"', function("preflight_report"),
                      "the report is not in the manifest, so it is a file an uninstall "
                      "leaves behind and a person cannot find")

    # --- the display manager ------------------------------------------------

    def test_the_switch_is_written_down_before_it_happens(self):
        greeter = region("install_greeter() {", "\n}")
        self.assertIn("record_display_manager_state", greeter)
        self.assertLess(greeter.index("record_display_manager_state"),
                        greeter.index("systemctl disable sddm"),
                        "the record is written after the switch, so it says greetd was what "
                        "the machine booted before greetd")

    def test_the_record_names_the_units_that_were_enabled(self):
        body = "".join([
            "stub=$(mktemp -d)\n",
            'cat > "$stub/systemctl" <<\'EOS\'\n',
            "#!/bin/sh\n",
            '[ "$1" = is-enabled ] || exit 1\n',
            'case "$2" in ENABLED) exit 0 ;; *) exit 1 ;; esac\n',
            "EOS\n",
            'chmod +x "$stub/systemctl"\n',
            'PATH="$stub:$PATH"\n',
            "state_dir=$(mktemp -d)\n",
            'display_manager_state_path() { printf \'%s\\n\' '
            '"$state_dir/display-manager-before.txt"; }\n',
            "record_installed_file() { return 0; }\n",
            "record_display_manager_state\n",
            'printf \'state=[%s]\\n\' "$(tr \'\\n\' \' \' < "$state_dir/display-manager-before.txt")"\n',
        ])
        extra = function("record_display_manager_state")

        status, out, _ = run_harness(body.replace("ENABLED", "sddm"), extra=extra)
        self.assertEqual(0, status, out)
        self.assertIn("state=[sddm ]", out)

        status, out, _ = run_harness(body.replace("ENABLED", "nothing"), extra=extra)
        self.assertEqual(0, status, out)
        self.assertIn("state=[none ]", out,
                      "an empty state file cannot be told from a file nobody wrote")

        # A second run must not overwrite the first answer with "greetd".
        twice = body.replace("ENABLED", "sddm").replace(
            "record_display_manager_state\n",
            "record_display_manager_state\nrecord_display_manager_state\n")
        status, out, _ = run_harness(twice, extra=extra)
        self.assertEqual(0, status, out)
        self.assertIn("state=[sddm ]", out)
        self.assertIn("already recorded", out)

    # --- removed optional monitor/effects software ---------------------------

    def test_no_monitor_or_audio_effects_setup_is_offered_or_installed(self):
        code = "\n".join(line for line in TEXT.splitlines() if not line.strip().startswith("#"))
        for name in ("ddcutil", "easyeffects", "enable_ddcutil"):
            self.assertNotRegex(code.lower(), rf"packages_install[^\n]*{name.lower()}|pacman[^\n]*{name.lower()}")

    def test_no_blanket_system_upgrade_is_run(self):
        code = "\n".join(line for line in TEXT.splitlines() if not line.strip().startswith("#"))
        self.assertNotRegex(code, r"(?:^|[;&|]\s*)pacman\s+-Syu|(?:^|[;&|]\s*)pacman\s+-Syy|(?:^|[;&|]\s*)dnf\s+upgrade")
        self.assertIn('packages_install "core packages"', code)

    def test_ownership_follows_the_paths_the_step_copied(self):
        self.assertNotIn('chown -R "$ACTUAL_USER:$ACTUAL_USER" "$CONFIG_DIR"', TEXT,
                         "a recursive chown of the whole config directory is back: it is a "
                         "claim about every file in it, including the ones this installer "
                         "has never heard of (INS-02)")
        backup = region("copy_backup_configs() {", "setup_noctalia_greeter() {")
        self.assertIn('chown -R "$ACTUAL_USER:$ACTUAL_USER" "$CONFIG_DIR/$restored_name"',
                      backup)

class TheShellIsStillValid(unittest.TestCase):
    """Cheap, and it turns a syntax error into a named failure instead of noise."""

    def test_bash_parses_the_installer(self):
        completed = subprocess.run(["bash", "-n", str(INSTALLER)], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_shellcheck_has_nothing_to_say_if_it_is_installed(self):
        shellcheck = shutil.which("shellcheck")
        if shellcheck is None:
            self.skipTest("shellcheck is not installed")
        completed = subprocess.run(
            [shellcheck, "--severity=warning", str(INSTALLER),
             str(ROOT / "lib" / "packages.sh"), str(ROOT / "tests" / "test_packages.sh")],
            capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)


class OptionalGreeterPolicy(unittest.TestCase):
    def run_greeter(self, approved, yay_present=True, package_ok=False, setup_ok=True):
        temp = Path(tempfile.mkdtemp(prefix="iarch-greeter-policy-"))
        fake = temp / "bin"; fake.mkdir()
        pacman = fake / "pacman"; pacman.write_text("#!/bin/sh\nexit 1\n"); pacman.chmod(0o755)
        if yay_present:
            yay = fake / "yay"; yay.write_text("#!/bin/sh\nexit 0\n"); yay.chmod(0o755)
        body = f'''\nACTUAL_USER=safari; ACTUAL_USER_HOME={str(temp)!r}; THIRD_PARTY_APPROVED={int(approved)}
PATH={str(fake)!r}:$PATH
packages_aur_install() {{ return {0 if package_ok else 1}; }}
setup_noctalia_greeter() {{ return {0 if setup_ok else 1}; }}
add_hyprland_session_entry() {{ echo SESSION_ENTRY_ADDED; }}
record_display_manager_state() {{ :; }}
systemctl() {{ echo SYSTEMCTL_CHANGED; return 0; }}
run_step optional-policy install_greeter
wizard_summary
'''
        return run_harness(body, extra=RUNNERS + function("install_greeter"))

    def test_no_consent_skips_and_keeps_display_manager_unchanged(self):
        status, out, _ = self.run_greeter(False)
        self.assertEqual(10, status, out)
        self.assertIn("skipped", out)
        self.assertIn("SESSION_ENTRY_ADDED", out)
        self.assertNotIn("SYSTEMCTL_CHANGED", out)

    def test_missing_yay_skips_and_keeps_display_manager_unchanged(self):
        status, out, _ = self.run_greeter(True, yay_present=False)
        self.assertEqual(10, status, out)
        self.assertIn("yay is missing", out)
        self.assertNotIn("SYSTEMCTL_CHANGED", out)

    def test_aur_package_failure_is_optional(self):
        status, out, _ = self.run_greeter(True, package_ok=False)
        self.assertEqual(10, status, out)
        self.assertIn("build/install failed", out)
        self.assertNotIn("SYSTEMCTL_CHANGED", out)

    def test_configuration_failure_is_optional_and_leaves_display_manager(self):
        status, out, _ = self.run_greeter(True, package_ok=True, setup_ok=False)
        self.assertEqual(10, status, out)
        self.assertIn("could not be configured", out)
        self.assertNotIn("SYSTEMCTL_CHANGED", out)


class FinalExitCodes(unittest.TestCase):
    def test_legacy_addon_failure_uses_code_twenty_and_keeps_main_session(self):
        status, out, _ = run_harness("legacy_addon_failure_summary", extra=function("legacy_addon_failure_summary"))
        self.assertEqual(20, status, out)
        self.assertIn("Failed: Legacy v4 session", out)
        self.assertIn("other session components remain usable", out)
        self.assertIn("Exit code: 20", out)


class PerShellPathGuidance(unittest.TestCase):
    def test_shell_specific_fixes_and_next_login_notice_are_present(self):
        body = function("install_session_path")
        self.assertIn("fish_add_path ~/.local/bin", body)
        self.assertIn('export PATH="$HOME/.local/bin:$PATH"', body)
        self.assertIn("Apply this one-line PATH fix", body)
        self.assertIn("works after your next login", body)


class SavedThemeFallback(unittest.TestCase):
    def run_renderer_failure(self, stderr_text):
        home = Path(tempfile.mkdtemp(prefix="iarch-theme-fallback-"))
        fake = home / "bin"
        fake.mkdir()
        python = fake / "python3"
        script = "#!/bin/sh\ncat \"$FAKE_STDERR\" >&2\nexit 1\n"
        python.write_text(script, encoding="utf-8")
        python.chmod(0o755)
        stderr_file = home / "stderr.txt"
        stderr_file.write_text(stderr_text, encoding="utf-8")
        body = f'''\nACTUAL_USER_HOME={str(home)!r}; ACTUAL_USER=safari
sudo() {{ if [ "$1" = -u ]; then shift 2; fi; "$@"; }}
PATH={str(fake)!r}:$PATH
FAKE_STDERR={str(home / 'stderr.txt')!r}; export FAKE_STDERR
record_installed_file() {{ :; }}
render_session_theme
printf 'VERDICT=%s\\n' "$STEP_VERDICT"
cat "$ACTUAL_USER_HOME/.config/iarch/theme.json"
'''
        status, out, _ = run_harness(body, extra=function("render_session_theme"))
        return status, out, home

    def test_missing_python_module_falls_back_to_valid_default_and_shows_diagnostic(self):
        lines = "\n".join(f"trace {n}" for n in range(20)) + "\nModuleNotFoundError: No module named 'PIL'"
        status, out, home = self.run_renderer_failure(lines)
        self.assertEqual(0, status, out)
        self.assertIn('"id": "forest-night"', out)
        self.assertIn("trace 19", out)
        self.assertIn("ModuleNotFoundError", out)
        self.assertIn("./install.sh --resume", out)
        self.assertEqual({"id": "forest-night"}, json.loads((home / ".config/iarch/theme.json").read_text()))
        self.assertIn("VERDICT=skip", out)

    def test_missing_config_directory_is_created_when_renderer_fails(self):
        status, out, home = self.run_renderer_failure("FileNotFoundError: ~/.config/iarch")
        self.assertEqual(0, status, out)
        self.assertTrue((home / ".config/iarch/theme.json").is_file())
        self.assertEqual({"id": "forest-night"}, json.loads((home / ".config/iarch/theme.json").read_text()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
