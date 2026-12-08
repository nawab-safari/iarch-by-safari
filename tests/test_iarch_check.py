# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""`iarch-check`: the read-only answer to "did the install work on this machine".

The tool is tested the way it is used: against a checkout that is intact, against
a checkout with one thing broken, and against a path that is not a checkout at
all. Each test names the finding it expects, because a self-check that reports
the right *number* of problems and the wrong *problem* is worse than none.

The launcher gets the checks the repository already makes of every launcher in
`scripts/`: it parses as bash, it carries the copyright line, and the linker
lists it, so `iarch-check` is a name the docs can tell a person to type.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import iarch_check as check  # noqa: E402

LAUNCHER = ROOT / "scripts" / "iarch-check.sh"
LINKER = ROOT / "scripts" / "iarch-link-cli.sh"


def make_checkout(directory: Path, *, broken_pack: str = "") -> Path:
    """A checkout-shaped directory: real payload, or symlinks to the real one."""
    root = directory / "checkout"
    root.mkdir()
    (root / "VERSION").write_text((ROOT / "VERSION").read_text(encoding="utf-8"), encoding="utf-8")
    for relative in ("iarch/shell/shell.qml", "data/design/themes.json",
                     "iarch/cli/theme_pack_cli.py"):
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("", encoding="utf-8")
    packs = root / "data" / "themes"
    packs.mkdir(parents=True)
    for pack_id in check.PACKS:
        # Copied, never linked: `validate_pack` refuses a pack root that is not a real
        # directory, and this fixture must be a checkout, not a shortcut past one.
        shutil.copytree(ROOT / "data" / "themes" / pack_id, packs / pack_id)
    return root


class TheReportTellsTheTruth(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)

    def findings(self, root: Path) -> dict:
        return {finding.check: finding for finding in check.collect(root)}

    def test_an_intact_checkout_has_no_failures(self):
        findings = check.collect(make_checkout(self.directory))
        failed = [finding.line() for finding in findings if finding.status == check.FAIL]
        self.assertEqual([], failed)
        self.assertEqual(0, check.exit_code(findings))

    def test_every_shipped_pack_is_checked_and_valid(self):
        findings = self.findings(make_checkout(self.directory))
        for pack_id in check.PACKS:
            with self.subTest(pack=pack_id):
                self.assertEqual(check.OK, findings[f"pack/{pack_id}"].status)

    def test_every_sound_is_48k_16_bit_mono_and_the_right_length(self):
        findings = self.findings(make_checkout(self.directory))
        for pack_id in check.PACKS:
            for event in check.SOUND_EVENTS:
                with self.subTest(pack=pack_id, event=event):
                    self.assertEqual(check.OK, findings[f"sounds/{pack_id}/{event}"].status)

    def test_a_pack_missing_a_document_is_a_failure_naming_it(self):
        root = make_checkout(self.directory, broken_pack="ember")
        (root / "data" / "themes" / "ember" / "motion.json").unlink()
        finding = self.findings(root)["pack/ember"]
        self.assertEqual(check.FAIL, finding.status)
        self.assertIn("motion.json", finding.message)
        self.assertEqual(1, check.exit_code(check.collect(root)))

    def test_an_invalid_pack_is_a_failure_with_the_schema_s_message(self):
        root = make_checkout(self.directory, broken_pack="ember")
        path = root / "data" / "themes" / "ember" / "theme.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["id"] = "not the directory"
        path.write_text(json.dumps(document), encoding="utf-8")
        finding = self.findings(root)["pack/ember"]
        self.assertEqual(check.FAIL, finding.status)
        self.assertIn("invalid", finding.message)

    def test_a_sound_that_is_not_the_format_the_pack_declares_is_a_failure(self):
        root = make_checkout(self.directory, broken_pack="ember")
        path = root / "data" / "themes" / "ember" / "sounds" / "switch.wav"
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(2)
            handle.setsampwidth(2)
            handle.setframerate(44100)
            handle.writeframes(b"\x00" * 4000)
        finding = self.findings(root)["sounds/ember/switch"]
        self.assertEqual(check.FAIL, finding.status)
        self.assertIn("44100 Hz", finding.message)
        self.assertIn("gen_sounds.py", finding.fix)

    def test_a_missing_sound_file_is_a_failure_and_a_disabled_one_is_not(self):
        root = make_checkout(self.directory, broken_pack="ember")
        (root / "data" / "themes" / "ember" / "sounds" / "volume.wav").unlink()
        findings = check.collect(root)
        by_name = {finding.check: finding for finding in findings}
        self.assertEqual(check.FAIL, by_name["sounds/ember/volume"].status)
        # The other two are untouched: one broken file does not condemn the pack.
        self.assertEqual(check.OK, by_name["sounds/ember/notification"].status)

    def test_a_path_that_is_not_a_checkout_exits_2(self):
        result = subprocess.run([sys.executable, str(ROOT / "tools" / "iarch_check.py"),
                                 "--repo", str(self.directory)],
                                capture_output=True, text=True, timeout=120)
        self.assertEqual(2, result.returncode)
        self.assertIn("not a checkout", result.stderr)

    def test_the_json_report_has_one_entry_per_finding(self):
        root = make_checkout(self.directory)
        result = subprocess.run([sys.executable, str(ROOT / "tools" / "iarch_check.py"),
                                 "--repo", str(root), "--json"],
                                capture_output=True, text=True, timeout=300)
        self.assertEqual(0, result.returncode, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(check.OK, report["findings"][0]["status"])
        self.assertEqual(len(report["findings"]),
                         sum(report["counts"].values()))
        self.assertEqual({"ok", "warn", "fail"}, set(report["counts"]))
        self.assertTrue(report["version"])

    def test_a_missing_optional_command_is_a_warning_and_never_a_failure(self):
        findings = check.check_commands()
        self.assertTrue(any(finding.check.startswith("optional/") for finding in findings))
        self.assertFalse([f for f in findings if f.status == check.FAIL])
        # A name nothing provides on this image must still be reported, with its fix.
        missing = [f for f in findings if f.status == check.WARN and f.fix]
        self.assertTrue(missing, "a missing command must name the command that installs it")

    def test_an_absent_theme_selection_is_a_warning_with_the_command_that_sets_it(self):
        findings = {f.check: f for f in check.check_user({"HOME": str(self.directory / "home")})}
        self.assertEqual(check.WARN, findings["theme/selection"].status)
        self.assertIn("iarch-theme apply", findings["theme/selection"].fix)

    def test_a_selection_naming_an_uninstalled_pack_is_a_failure(self):
        home = self.directory / "home"
        config = home / ".config" / "iarch"
        config.mkdir(parents=True)
        (config / "theme.json").write_text(json.dumps({"id": "not-a-pack", "engine": "ishell"}),
                                           encoding="utf-8")
        findings = {f.check: f for f in check.check_user({"HOME": str(home)})}
        self.assertEqual(check.FAIL, findings["theme/installed"].status)

    def test_a_corrupt_selection_says_so_instead_of_tracebacking(self):
        home = self.directory / "home"
        config = home / ".config" / "iarch"
        config.mkdir(parents=True)
        (config / "theme.json").write_text("{not json", encoding="utf-8")
        findings = {f.check: f for f in check.check_user({"HOME": str(home)})}
        self.assertEqual(check.FAIL, findings["theme/selection"].status)
        self.assertIn("cannot be read", findings["theme/selection"].message)


class TheLauncherIsReachable(unittest.TestCase):
    def test_it_parses_as_bash_and_carries_the_copyright_line(self):
        text = LAUNCHER.read_text(encoding="utf-8")
        self.assertIn("Copyright (C) 2026 Safari", text.splitlines()[1])
        result = subprocess.run(["bash", "-n", str(LAUNCHER)], capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr)

    def test_the_linker_lists_it_so_the_name_resolves_after_an_install(self):
        self.assertIn('"iarch-check:scripts/iarch-check.sh"', LINKER.read_text(encoding="utf-8"))

    def test_help_names_the_two_switches_and_the_exit_status(self):
        result = subprocess.run(["bash", str(LAUNCHER), "--help"], capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr)
        for word in ("--json", "--quiet", "Exit status"):
            self.assertIn(word, result.stdout)

    def test_an_unknown_argument_is_refused(self):
        result = subprocess.run(["bash", str(LAUNCHER), "--everything"], capture_output=True, text=True)
        self.assertEqual(2, result.returncode)
        self.assertIn("unknown argument", result.stderr)

    def test_it_runs_against_this_checkout_without_root(self):
        result = subprocess.run(["bash", str(LAUNCHER), "--quiet"], capture_output=True, text=True,
                                timeout=300)
        # 0 or 1 depending on what this machine has installed; never 2 or a traceback.
        self.assertIn(result.returncode, (0, 1), result.stderr)
        self.assertIn("iArch by Safari", result.stdout)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
