# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""What a stopped install says it touched, and where the backups are.

Purpose
    Part 6's acceptance had two halves. "A second run changes nothing" needs a machine.
    "A failed run reports exactly what it touched and where the backups are" does not —
    it is a question about a sentence, and a sentence can be run.

    The report used to print three *patterns*: where the manifest would be, a
    `<name>.bak.<timestamp>` template, and `/etc/pacman.conf.bak.<epoch seconds>`. Each
    was true and none was an answer. A person whose install stopped needs to see the
    files, because the whole reason they are reading it is that they cannot guess.

Inputs
    The functions `failed_run_report`, `manifest_lines` and `install_manifest_path`,
    extracted from ``install.sh`` and executed — not re-implemented here — against a
    temporary home with a manifest and backups in it.

Outputs
    Assertions on what the report printed, including that it prints nothing it cannot
    point at.
"""
from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / 'install.sh'
TEXT = INSTALLER.read_text(encoding='utf-8')


def function(name: str) -> str:
    """One whole shell function, closing brace included, out of the installer."""
    start_anchor = f'{name}() {{'
    assert TEXT.count(start_anchor) == 1, f'{name} is not defined exactly once'
    start = TEXT.index(start_anchor)
    end = TEXT.index('\n}', start)
    return TEXT[start:end] + '\n}\n'


HARNESS = """#!/usr/bin/env bash
set -uo pipefail
ACTUAL_USER_HOME=%r
CONFIG_DIR=%r
BACKUP_TIMESTAMP=%r
PACMAN_CONF_BACKUP=%r
"""


class TheReportNamesRealPaths(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.home = Path(self.directory.name) / 'home'
        self.config = self.home / '.config'
        (self.config / 'hypr').mkdir(parents=True)
        self.state = self.home / '.local' / 'state' / 'iarch'
        self.state.mkdir(parents=True)
        self.manifest = self.state / 'install-manifest.txt'
        self.stamp = '20261206-120000-000000000-1234'

    def run_report(self, *, manifest_lines=(), backups=(), pacman=None, stamp=None):
        if manifest_lines:
            self.manifest.write_text('\n'.join(manifest_lines) + '\n', encoding='utf-8')
        made = []
        for name in backups:
            path = self.config / f'{name}.bak.{self.stamp}'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('replaced', encoding='utf-8')
            made.append(path)
        pacman_path = ''
        if pacman:
            pacman_path = str(Path(self.directory.name) / 'pacman.conf.bak.1700000000')
            Path(pacman_path).write_text('replaced', encoding='utf-8')
        script = Path(self.directory.name) / 'harness.sh'
        script.write_text(
            HARNESS % (str(self.home), str(self.config),
                       self.stamp if stamp is None else stamp, pacman_path)
            + function('install_manifest_path')
            + function('manifest_lines')
            + function('failed_run_report') + '\nfailed_run_report\n',
            encoding='utf-8')
        completed = subprocess.run(['bash', str(script)], capture_output=True, text=True,
                                   timeout=30)
        self.assertEqual(0, completed.returncode, completed.stderr)
        return completed.stdout + completed.stderr, made

    def test_a_run_that_stopped_before_deploying_says_so_rather_than_showing_a_pattern(self):
        output, _ = self.run_report(stamp='')
        self.assertIn('none recorded', output)
        self.assertIn('stopped before configuration was deployed', output)
        self.assertNotIn('<timestamp>', output, 'the report still describes a name instead of showing one')
        self.assertNotIn('<epoch', output)

    def test_the_files_it_created_are_counted_and_the_list_is_named(self):
        output, _ = self.run_report(manifest_lines=[
            '/home/safari/.config/hypr/hyprland.lua',
            '/home/safari/.config/hypr/generated/keybinds.lua',
            '/home/safari/.local/share/applications/dev.safari.iarch.settings.desktop'])
        self.assertIn('3', output)
        self.assertIn(str(self.manifest), output)

    def test_a_manifest_with_blank_lines_does_not_inflate_the_count(self):
        output, _ = self.run_report(manifest_lines=['/a', '', '/b', '   '])
        self.assertIn('files it created   2', output)

    def test_a_run_that_deployed_and_found_nothing_to_move_says_that_instead(self):
        output, _ = self.run_report()
        self.assertIn('nothing existed to move aside', output)

    def test_each_backup_this_run_made_is_named_in_full(self):
        output, made = self.run_report(manifest_lines=['/a'], backups=['hypr', 'kitty'])
        for path in made:
            self.assertIn(str(path), output, 'a backup exists and the report did not name it')
        self.assertIn('backups it made    2', output)

    def test_a_backup_from_an_earlier_run_is_not_claimed_as_this_ones(self):
        output, made = self.run_report(backups=['hypr'])
        older = self.config / 'kitty.bak.20260101-000000-000000000-9999'
        older.write_text('older', encoding='utf-8')
        self.assertNotIn(str(older), output,
                         'a run claimed a backup it did not make')
        self.assertIn(str(made[0]), output)

    def test_pacman_conf_is_named_when_it_was_backed_up_and_silent_otherwise(self):
        output, _ = self.run_report(pacman=True)
        self.assertIn('pacman.conf', output)
        self.assertIn('pacman.conf.bak.1700000000', output)
        quiet, _ = self.run_report()
        self.assertNotIn('pacman.conf.bak.', quiet,
                         'the report named a pacman.conf backup that does not exist')

    def test_it_says_nothing_at_all_about_a_path_it_could_not_check(self):
        """Every line is either a count, a path that exists, or a stated absence."""
        output, made = self.run_report(manifest_lines=['/a'], backups=['hypr'])
        for line in output.splitlines():
            if '/' not in line:
                continue
            for token in [part for part in line.split() if part.startswith('/')]:
                self.assertTrue(Path(token).exists() or token == str(self.manifest)
                                or token == str(self.config) or token.endswith('<name>.bak.<timestamp>'),
                                f'{token} is named and does not exist')


class TheSummaryUsesTheReport(unittest.TestCase):
    def test_the_summary_calls_the_report_rather_than_printing_patterns(self):
        body = TEXT[TEXT.index('def nothing'):] if 'def nothing' in TEXT else TEXT
        summary = body[body.index('wizard_summary() {'):]
        summary = summary[:summary.index('\n}')]
        self.assertIn('failed_run_report', summary,
                      'the summary stopped calling the report, so a stopped run is back '
                      'to printing templates')
        self.assertNotIn('<name>.bak.<timestamp>', summary)
        self.assertNotIn('bak.<epoch', summary)

    def test_installer_does_not_claim_a_pacman_config_backup_it_never_creates(self):
        # The current installer leaves repository configuration untouched; the
        # failed-run report only displays a backup when another step supplied one.
        self.assertNotIn('PACMAN_CONF_BACKUP="/etc/pacman.conf.bak.', TEXT)
        self.assertIn('${PACMAN_CONF_BACKUP:-}', TEXT)


if __name__ == '__main__':  # pragma: no cover
    unittest.main()
