# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""`fedora_install.sh` asks its questions the way `install.sh` does.

Purpose
    The Fedora installer had nine bare ``read -r -p`` prompts, each in its own
    ``while true`` loop that printed "Please answer 'y' or 'n'." and asked
    again. On a closed stdin ``read`` returns at once with an empty answer, so
    an unattended run of that loop is an infinite loop printing the same line;
    and an answer it did not recognise was never the default the prompt had
    just advertised. It also had no arguments at all, so ``--yes`` was not a
    thing it could be given.

Inputs
    ``fedora_install.sh`` and ``lib/iarch-common.sh``, read and sliced, then the
    prompt helpers executed in a real bash against a closed pipe and against
    answers.

Outputs
    Assertions. The two worth keeping: an end of input takes the advertised
    default instead of looping, and ``--yes`` takes *that* default rather than
    yes -- which is the difference at the prompt whose default is no.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = ROOT / "fedora_install.sh"
COMMON = ROOT / "lib" / "iarch-common.sh"
TEXT = INSTALLER.read_text(encoding="utf-8")

#: Every interactive read in the installer. There are none left, and this is how
#: a new one is noticed.
BARE_READ = re.compile(r"(?m)^\s*read\s+(-r\s+)?(-p\s+)?\"")


def function(text: str, name: str) -> str:
    """One whole shell function, closing brace included."""
    start = text.index(f"{name}() {{")
    end = text.index("\n}\n", start) + len("\n}\n")
    return text[start:end]


class NoBarePromptsAreLeft(unittest.TestCase):
    def test_no_read_prompts_remain(self):
        self.assertEqual([], BARE_READ.findall(TEXT),
                         "a bare prompt is a prompt that can loop on a closed stdin")

    def test_the_installer_takes_the_same_two_arguments(self):
        self.assertIn("--yes|-y)", TEXT)
        self.assertIn("--help|-h)", TEXT)
        self.assertIn("unknown argument", TEXT)


class TheSharedHelpersBehave(unittest.TestCase):
    """The prompt helpers, run rather than read."""

    def run_helper(self, body: str, answers: str = "", env: dict | None = None):
        directory = Path(tempfile.mkdtemp(prefix="iarch-prompts-"))
        try:
            script = directory / "harness.sh"
            script.write_text(
                "#!/usr/bin/env bash\nset -uo pipefail\n"
                f". {COMMON}\n" + body, encoding="utf-8")
            completed = subprocess.run(["bash", str(script)], capture_output=True, text=True,
                                       input=answers, timeout=20,
                                       env={**os.environ, **(env or {})})
            return completed.returncode, completed.stdout, completed.stderr
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    def test_an_end_of_input_takes_the_advertised_default(self):
        """The loop that used to run forever is now one answer."""
        status, out, err = self.run_helper(
            "iarch::ask_default 'Proceed? (y/n): ' n\n", answers="")
        self.assertEqual(0, status, err)
        self.assertEqual("n\n", out)
        self.assertIn("taking the advertised default", err)

    def test_a_default_that_is_yes_is_taken_as_yes_only_when_it_is_advertised(self):
        _, out, _ = self.run_helper("iarch::ask_default 'Proceed? (y/n): ' y\n", answers="")
        self.assertEqual("y\n", out)

    def test_a_typed_answer_wins(self):
        _, out, _ = self.run_helper("iarch::ask_default 'Proceed? (y/n): ' n\n", answers="y\n")
        self.assertEqual("y\n", out)

    def test_assume_yes_takes_the_default_and_not_yes(self):
        """The whole point of the flag: at a prompt whose default is no, it is no."""
        _, out, err = self.run_helper("iarch::ask_default 'Proceed? (y/n): ' n\n",
                                      answers="", env={"IARCH_ASSUME_YES": "1"})
        self.assertEqual("n\n", out)
        self.assertIn("assumed", err)

    def test_a_choice_refuses_what_it_was_not_offered(self):
        _, out, _ = self.run_helper(
            "iarch::ask_choice 'Option (0-2): ' 1 0 1 2\n", answers="7\n2\n")
        self.assertEqual("2\n", out)

    def test_a_choice_falls_back_to_its_default_when_nothing_is_read(self):
        status, out, err = self.run_helper(
            "iarch::ask_choice 'Option (0-2): ' 1 0 1 2\n", answers="")
        self.assertEqual(0, status, err)
        self.assertEqual("1\n", out)

    def test_a_choice_keeps_asking_its_own_question(self):
        """A re-ask that lost its prompt would print a bare 'Please choose'."""
        _, _, err = self.run_helper("iarch::ask_choice 'Option (0-2): ' 1 0 1 2\n",
                                    answers="7\n2\n")
        self.assertIn("Please choose one of: 0 1 2", err)
        self.assertEqual(2, err.count("Option (0-2):"), err)

    def test_the_answer_and_the_prompt_do_not_mix(self):
        """A prompt on stdout would land in the caller's variable."""
        _, out, _ = self.run_helper("iarch::ask_default 'Proceed? (y/n): ' n\n", answers="")
        self.assertNotIn("Proceed?", out)


class TheAnswerIsNotTheDefaultInDisguise(unittest.TestCase):
    """`ask_yes_no` turns an answer into yes or no, and nothing else."""

    def setUp(self):
        self.body = function(TEXT, "ask_yes_no")

    def run_ask(self, answers: str, default: str = "n"):
        directory = Path(tempfile.mkdtemp(prefix="iarch-yesno-"))
        try:
            script = directory / "harness.sh"
            script.write_text("#!/usr/bin/env bash\nset -uo pipefail\n"
                              f". {COMMON}\n{self.body}\n"
                              f"ask_yes_no 'Go? (y/n): ' {default}\n", encoding="utf-8")
            completed = subprocess.run(["bash", str(script)], capture_output=True, text=True,
                                       input=answers, timeout=20)
            return completed.stdout.strip()
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    def test_yes_means_yes(self):
        for answer in ("y\n", "Y\n", "yes\n", "YES\n"):
            with self.subTest(answer=answer):
                self.assertEqual("yes", self.run_ask(answer))

    def test_anything_else_means_no(self):
        for answer in ("n\n", "no\n", "maybe\n", "\n", "true\n"):
            with self.subTest(answer=answer):
                self.assertEqual("no", self.run_ask(answer))

    def test_an_empty_answer_takes_the_default(self):
        """The default is the installer's, not this helper's, so it can differ."""
        self.assertEqual("yes", self.run_ask("", default="y"))
        self.assertEqual("no", self.run_ask("", default="n"))


class TheReadOnlyReportComesFirst(unittest.TestCase):
    """The report needs no root, so it runs before the check that demands it."""

    def test_the_report_arguments_exist(self):
        self.assertIn("--preflight-only)", TEXT)
        self.assertIn("tools/preflight.py", TEXT)

    def test_the_report_runs_before_the_root_check(self):
        self.assertLess(TEXT.index("tools/preflight.py"), TEXT.index("This script must be run as root."),
                        "a report that needs no root should not be behind the check that needs it")

    def test_the_report_runs_before_the_first_question(self):
        self.assertLess(TEXT.index("tools/preflight.py"), TEXT.index("Would you like to proceed?"))

    def test_it_prints_the_report_and_nothing_else(self):
        completed = subprocess.run(["bash", str(INSTALLER), "--preflight-only"],
                                   capture_output=True, text=True, timeout=180,
                                   env={**os.environ, "HOME": "/tmp"})
        self.assertEqual(0, completed.returncode, completed.stderr)
        self.assertIn("Hardware & compatibility (read-only)", completed.stdout)
        self.assertNotIn("This script must be run as root", completed.stdout + completed.stderr)


class ThePromptsThatMatterDefaultToNo(unittest.TestCase):
    """A change that outlasts the run is not taken because nobody was there."""

    DEFAULTS = {
        "Would you like to proceed? (y/n): ": "n",
        "Do you want to install optional Flatpak packages? (y/n): ": "n",
        "Do you want to install gaming packages (steam, mangohud, wine, winetricks)? (y/n): ": "n",
        "Do you want to install Bluetooth packages and enable the Bluetooth service? (y/n): ": "n",
        "Do you want to restore config files from backup? (y/N): ": "n",
        "Would you like to reboot now? (y/n): ": "n",
    }

    def test_each_dangerous_prompt_advertises_no(self):
        for prompt, default in self.DEFAULTS.items():
            with self.subTest(prompt=prompt):
                self.assertIn(f'ask_yes_no "{prompt}" {default}', TEXT,
                              "the prompt's advertised default changed or the call is gone")

    def test_no_loop_asks_the_same_question_twice(self):
        """Both loops that asked again are single questions now."""
        self.assertNotIn("Please answer 'y' or 'n'", TEXT)
        self.assertEqual(0, TEXT.count("while true; do"), "a prompt loop is back")

    def test_the_installer_refuses_a_pipe_before_asking(self):
        self.assertIn("! -t 0", TEXT)
        self.assertIn("no terminal to ask questions on", TEXT)


if __name__ == "__main__":
    unittest.main()
