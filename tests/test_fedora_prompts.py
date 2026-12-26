# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Fedora is a single-entry-point adapter, not a second installer implementation."""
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
MODE = ROOT / "lib/installer-modes/fedora.sh"
COMMON = ROOT / "lib/iarch-common.sh"
TEXT = MODE.read_text(encoding="utf-8")


class FedoraAdapterContract(unittest.TestCase):
    def test_legacy_entrypoint_delegates_to_the_single_installer(self):
        text = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("install.sh", text)
        self.assertEqual(2, len(text.splitlines()))

    def test_adapter_has_read_only_preflight_before_root_or_mutation(self):
        self.assertIn("--preflight-only", TEXT)
        self.assertLess(TEXT.index("tools/preflight.py"), TEXT.index("EUID"))
        self.assertLess(TEXT.index("tools/preflight.py"), TEXT.index("dnf install"))
        result = subprocess.run([str(ROOT / "install.sh"), "--distro", "fedora", "--preflight-only"],
                                cwd=ROOT, text=True, capture_output=True, timeout=30)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Hardware & compatibility (read-only)", result.stdout)
        self.assertNotIn("dnf install", result.stdout)
        self.assertIn('exec sudo -- bash "$SCRIPT_DIR/install.sh" --distro fedora', TEXT)

    def test_only_consent_and_detected_bluetooth_questions_remain(self):
        prompts = re.findall(r'iarch::ask_default ["\']([^"\']+)', TEXT)
        self.assertEqual(2, len(prompts), prompts)
        self.assertIn("Continue? (y/N): ", prompts)
        self.assertIn("Bluetooth adapter detected.", prompts[1])
        self.assertNotRegex(TEXT, r'(?m)^\\s*read\\s+-r\\s+-p')
        package_block = TEXT.split("PACKAGES=(", 1)[1].split(")", 1)[0].lower()
        self.assertNotIn("flatpak", package_block)
        self.assertNotIn("steam", package_block)
        self.assertNotIn("easyeffects", package_block)

    def test_deprecated_arguments_are_ignored_and_unknown_arguments_refused(self):
        ignored = subprocess.run(["bash", str(MODE), "--gaming=steam"],
                                 text=True, capture_output=True, timeout=15)
        self.assertNotEqual(0, ignored.returncode)
        self.assertIn("deprecated and ignored", ignored.stderr)
        unknown = subprocess.run(["bash", str(MODE), "--invented"],
                                 text=True, capture_output=True, timeout=15)
        self.assertEqual(2, unknown.returncode)
        self.assertIn("unknown argument", unknown.stderr)

    def test_pipe_is_refused_before_installation_or_prompt(self):
        result = subprocess.run(["bash", str(MODE)], input="", text=True,
                                 capture_output=True, timeout=20)
        self.assertNotEqual(0, result.returncode)
        self.assertTrue(any(message in result.stderr for message in
                            ("interactive terminal", "request targeted sudo", "identify the normal desktop user", "Preflight did not pass")),
                        result.stderr)
        self.assertNotIn("dnf install", result.stdout + result.stderr)


class SharedPromptLibrary(unittest.TestCase):
    """The Arch and Fedora entrypoints use the same EOF/default helper library."""
    def run_helper(self, body, answers="", extra_env=None):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "helper.sh"
            script.write_text(f"#!/usr/bin/env bash\nset -uo pipefail\n. {COMMON}\n{body}", encoding="utf-8")
            return subprocess.run(["bash", str(script)], input=answers, text=True,
                                  capture_output=True, timeout=15,
                                  env={**os.environ, **(extra_env or {})})

    def test_closed_input_and_yes_flag_take_advertised_default(self):
        for env in ({}, {"IARCH_ASSUME_YES": "1"}):
            result = self.run_helper("iarch::ask_default 'Continue? (y/n): ' n\n", extra_env=env)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual("n\n", result.stdout)

    def test_typed_answer_overrides_default(self):
        result = self.run_helper("iarch::ask_default 'Continue? (y/n): ' n\n", "y\n")
        self.assertEqual("y\n", result.stdout)


if __name__ == "__main__":
    unittest.main()
