#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Deprecated AUR helper flags must not trigger repository or package side effects."""
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DeprecatedYayFlags(unittest.TestCase):
    def test_legacy_session_has_a_source_gate_before_it_runs(self):
        text = (ROOT / "install.sh").read_text(encoding="utf-8")
        gate = text.index('fatal_step "Required third-party source" confirm_required_third_party_source')
        legacy = text.index('fatal_step "Legacy v4 session" install_legacy_session_payload')
        self.assertLess(gate, legacy)
        self.assertIn("Noctalia v4.4.0 source from GitHub", text)
        self.assertIn("LEGACY_SOURCE_APPROVED=1", text)
        self.assertIn("--approve-source", text)
        self.assertIn("--yes does not approve it", text)


    def test_yay_flag_is_accepted_and_ignored(self):
        result = subprocess.run([str(ROOT / "install.sh"), "--yay", "--help"],
                                cwd=ROOT, text=True, capture_output=True, timeout=20)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("deprecated and ignored", result.stderr)
        self.assertNotIn("--yay", result.stdout)

    def test_no_automatic_yay_build_or_repository_handover_remains(self):
        text = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertNotIn("prepare_yay() {", text)
        self.assertNotIn("packages_use_yay", text)
        self.assertNotIn("makepkg -si", text)


if __name__ == "__main__":
    unittest.main()
