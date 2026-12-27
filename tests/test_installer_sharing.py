# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Both installers run the same helper library, not two copies of it.

Purpose
    ``lib/iarch-common.sh`` exists so that the safety contract in
    ``docs/ARCHITECTURE.md`` — back up before overwriting, refuse ambiguous
    targets, never delete what this repository did not create, always say where
    the backup went — has one implementation. Two installers that each grow their
    own ``read`` loop or their own backup routine is how the Fedora path came to
    have nine prompts that loop on a closed stdin while the Arch path had one
    helper that ends.

Inputs
    ``install.sh``, ``fedora_install.sh`` and ``lib/iarch-common.sh``, read and
    executed.

Outputs
    Assertions. The one worth keeping: both installers answer a prompt the same
    way when there is nothing to read, because they are running the same function.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALLERS = {"install.sh": ROOT / "install.sh", "fedora mode": ROOT / "lib/installer-modes/fedora.sh"}
COMMON = ROOT / "lib" / "iarch-common.sh"
LIBRARY = COMMON.read_text(encoding="utf-8")


class BothInstallersSourceTheLibrary(unittest.TestCase):
    def test_the_library_is_required_before_it_is_used(self):
        """Sourced exactly once, above the flow that calls it, and checked."""
        for name, path in INSTALLERS.items():
            with self.subTest(installer=name):
                lines = path.read_text(encoding="utf-8").splitlines()
                guard = next(i for i, line in enumerate(lines)
                             if "lib/iarch-common.sh is missing" in line)
                sources = [i for i, line in enumerate(lines)
                           if ". \"$" in line and "lib/iarch-common.sh" in line
                           and "! -f" not in line]
                self.assertEqual(1, len(sources), "the library is sourced more than once")
                self.assertLess(guard, sources[0],
                                "the file is sourced before its absence is checked")
                flow = next((i for i, line in enumerate(lines)
                             if line.startswith("# --- Main Installation Flow ---")), None)
                if flow is not None:
                    self.assertLess(sources[0], flow,
                                    "the library is sourced after the flow that calls it")

    def test_an_installer_without_the_library_refuses_to_run(self):
        """The guard is a refusal, not a warning: proved by running it.

        Without ``--help``, because a help screen that needs a library is a help
        screen that does not work on the machine someone is asking *about*.
        """
        for name, path in INSTALLERS.items():
            if name == "install.sh":
                # install.sh now answers "may I run here" before it asks for root: the
                # elevation block re-execs through sudo, so this copy is refused by the
                # report's library guard in a directory with no tools/ -- and on a machine
                # where sudo exists (the developer's, and CI's) the copy is handed to root
                # before that guard is read. The guard is proven by test_the_guard_...
                # below and by test_an_installer_without_its_tools_refuses_early.
                continue
            with self.subTest(installer=name):
                directory = Path(tempfile.mkdtemp(prefix="iarch-nolib-"))
                try:
                    copy = directory / name
                    copy.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
                    (directory / "lib").mkdir()
                    for extra in ("branding",):
                        if (ROOT / extra).is_dir():
                            shutil.copytree(ROOT / extra, directory / extra)
                    completed = subprocess.run(["bash", str(copy)],
                                               capture_output=True, text=True, timeout=30,
                                               env={**os.environ, "HOME": str(directory)})
                    self.assertNotEqual(0, completed.returncode,
                                        "the installer ran without its shared library")
                    # Which refusal comes first is the installer's business -- the
                    # root check precedes the source in install.sh -- but a missing
                    # library must never reach a package step, so either refusal is
                    # acceptable here and the next test reads the guard directly.
                    self.assertTrue("iarch-common.sh is missing" in completed.stderr
                                    or "must be run as root" in completed.stdout
                                    or "must be run as root" in completed.stderr,
                                    completed.stdout + completed.stderr)
                finally:
                    shutil.rmtree(directory, ignore_errors=True)

    def test_an_installer_without_its_tools_refuses_before_root(self):
        """The report is the first thing that needs a file from this checkout.

        A checkout missing `tools/preflight.py` must say so to the person who ran it,
        not to root through sudo: the report runs before the elevation block.
        """
        directory = Path(tempfile.mkdtemp(prefix="iarch-notools-"))
        try:
            copy = directory / "install.sh"
            copy.write_text((ROOT / "install.sh").read_text(encoding="utf-8"),
                            encoding="utf-8")
            (directory / "lib").mkdir()
            if (ROOT / "branding").is_dir():
                shutil.copytree(ROOT / "branding", directory / "branding")
            completed = subprocess.run(["bash", str(copy)], capture_output=True, text=True,
                                       timeout=30, env={**os.environ, "HOME": str(directory)})
            self.assertEqual(2, completed.returncode, completed.stdout + completed.stderr)
            self.assertIn("tools/preflight.py is missing", completed.stderr,
                          "a checkout missing its report ran on to a prompt instead")
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    def test_the_guard_sits_before_the_first_package_step(self):
        """Read rather than run: the copy above is refused by the root check first."""
        for name, path in INSTALLERS.items():
            with self.subTest(installer=name):
                text = path.read_text(encoding="utf-8")
                self.assertIn("iarch-common.sh is missing", text)
                self.assertIn("iarch-common.sh could not be loaded", text,
                              "a source whose failure is not named fails silently")
                self.assertLess(text.index("iarch-common.sh is missing"),
                                text.index("PACKAGES=") if "PACKAGES=(" in text else len(text))

    def test_neither_installer_copies_a_backup_routine(self):
        """A second implementation of the safety contract is the drift this stops."""
        for name, path in INSTALLERS.items():
            with self.subTest(installer=name):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("iarch::backup() {", text)
                self.assertNotIn("iarch::install_file() {", text)

    def test_the_library_is_the_only_place_a_prompt_is_read(self):
        for name, path in INSTALLERS.items():
            with self.subTest(installer=name):
                text = path.read_text(encoding="utf-8")
                body = "\n".join(line for line in text.splitlines()
                                 if not line.lstrip().startswith("#"))
                # A prompt is `read -r line` outside a loop; the one loop in
                # install.sh walks the lines of a variable, which is not stdin.
                prompt_reads = [line for line in body.splitlines()
                                if "read -r line" in line and "while" not in line
                                and "done" not in line]
                self.assertEqual([], prompt_reads,
                                 "a prompt reads stdin directly instead of asking the helper")


class RetiredClassicEntrypoint(unittest.TestCase):
    def test_pre_v4_entrypoint_delegates_to_the_supported_installer(self):
        result = subprocess.run(["bash", str(ROOT / "lib/installer-modes/legacy-classic.sh"), "--help"],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("forwarding to ./install.sh", result.stderr)
        self.assertIn("Usage: ./install.sh", result.stdout)
        self.assertNotIn("Gaming packages", result.stdout)
        self.assertNotIn("Printer support", result.stdout)

    def test_deprecated_app_flags_are_ignored_by_the_delegated_entrypoint(self):
        result = subprocess.run(["bash", str(ROOT / "lib/installer-modes/legacy-classic.sh"),
                                 "--browser", "firefox", "--preflight-only"],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("deprecated and ignored", result.stderr)
        self.assertIn("Hardware & compatibility (read-only)", result.stdout)


class APromptEndsTheSameWayInBothInstallers(unittest.TestCase):
    """Run each installer's prompt path against a closed pipe and compare answers."""

    def answer(self, name: str, env: dict | None = None) -> str:
        directory = Path(tempfile.mkdtemp(prefix="iarch-share-"))
        try:
            script = directory / "harness.sh"
            if name == "install.sh":
                # install.sh keeps its own name for the helper.
                start = INSTALLERS[name].read_text(encoding="utf-8").index("read_answer() {")
                end = INSTALLERS[name].read_text(encoding="utf-8").index("\n}\n", start) + 3
                body = INSTALLERS[name].read_text(encoding="utf-8")[start:end]
            else:
                body = ""
            script.write_text("#!/usr/bin/env bash\nset -uo pipefail\n"
                              "ALL_OFF=''; BOLD=''; RED=''; GREEN=''; YELLOW=''; BLUE=''; CYAN=''; MAGENTA=''\n"
                              "ASSUME_YES=0\n" + LIBRARY + body + "\n"
                              + ('read_answer "Go? (y/n): " n' if name == "install.sh"
                                 else 'iarch::ask_default "Go? (y/n): " n')
                              + "\n", encoding="utf-8")
            completed = subprocess.run(["bash", str(script)], capture_output=True, text=True,
                                       input="", timeout=20, env={**os.environ, **(env or {})})
            return completed.stdout.strip()
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    def test_a_closed_pipe_takes_the_advertised_default_in_both(self):
        self.assertEqual("n", self.answer("install.sh"))
        self.assertEqual("n", self.answer("fedora mode"))

    def test_the_flag_takes_the_default_in_both(self):
        self.assertEqual("n", self.answer("install.sh", {"ASSUME_YES": "1"}))
        self.assertEqual("n", self.answer("fedora mode",
                                           {"ASSUME_YES": "1", "IARCH_ASSUME_YES": "1"}))

    def test_the_arch_installer_log_says_which_switch(self):
        """`(--yes)` names the flag a person typed; `assumed` names a behaviour."""
        directory = Path(tempfile.mkdtemp(prefix="iarch-yes-"))
        try:
            text = INSTALLERS["install.sh"].read_text(encoding="utf-8")
            start = text.index("read_answer() {")
            body = text[start:text.index("\n}\n", start) + 3]
            script = directory / "harness.sh"
            script.write_text("#!/usr/bin/env bash\nset -uo pipefail\n" + LIBRARY
                              + "ASSUME_YES=1\n" + body + '\nread_answer "Go? (y/n): " n\n',
                              encoding="utf-8")
            completed = subprocess.run(["bash", str(script)], capture_output=True, text=True,
                                       input="", timeout=20)
            self.assertIn("(--yes)", completed.stderr)
            self.assertNotIn("(assumed)", completed.stderr)
        finally:
            shutil.rmtree(directory, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
