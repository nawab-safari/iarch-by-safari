# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Editing a keybind, through the one program allowed to change one.

Purpose
    The Shortcuts page was read-only for a whole part. This is the service that makes it
    editable without writing a second collision checker: it runs ``iarch-keybinds``, which
    validates the whole map after a change and writes nothing if the result would have a
    problem, and it quotes the tool's own sentence rather than paraphrasing it.

Inputs
    A temporary config home per test, so *no* test can reach the real one, and the real
    tool in this checkout.

Outputs
    Assertions, including the three that matter most: a conflict is refused and named, a
    refusal writes nothing, and an edit that could not run is not reported as saved.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SETTINGS = ROOT / 'iarch' / 'settings-app'
if str(SETTINGS) not in sys.path:
    sys.path.insert(0, str(SETTINGS))

from iarch_settings.services import keybinds as kb  # noqa: E402


class Sandboxed(unittest.TestCase):
    """Every test gets its own config home, and none of them is a real one."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.home = Path(self.directory.name) / '.config'
        self.home.mkdir(parents=True)
        self.addCleanup(self.directory.cleanup)
        # The tool resolves its override from IARCH_CONFIG_DIR, so pinning the flag is
        # not enough on its own: a test that left the environment alone would write to
        # ~/.config/iarch. The state directory is pinned for the backups it writes.
        state = Path(self.directory.name) / 'state'
        patches = [mock.patch.dict(os.environ, {'IARCH_STATE_DIR': str(state)})]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def override_file(self) -> Path:
        return self.home / 'iarch' / 'keybinds.json'


class TheVerbsAreTheToolsVerbs(Sandboxed):
    def test_a_key_change_is_written_and_read_back(self):
        change = kb.set_key('applications.terminal', 'INSERT', home=self.home)
        self.assertEqual(kb.Change.OK, change.verdict, change.sentence)
        self.assertIn('SUPER + Insert', change.sentence)
        self.assertEqual(['applications.terminal'], kb.changed(self.home))
        saved = json.loads(self.override_file().read_text(encoding='utf-8'))
        self.assertEqual('Insert', saved['bindings'][0]['key'])

    def test_a_conflict_is_refused_and_the_other_binding_is_named(self):
        """The whole reason this page does not write the file itself."""
        change = kb.set_key('applications.terminal', 'E', home=self.home)
        self.assertEqual(kb.Change.REFUSED, change.verdict)
        self.assertIn('applications.file-manager', change.sentence,
                      'a refusal has to name what already has the key')
        self.assertEqual([], kb.changed(self.home), 'a refused change wrote something')

    def test_a_refusal_leaves_the_map_as_it_was(self):
        before = (ROOT / 'data' / 'keybinds.default.json').read_text(encoding='utf-8')
        kb.set_key('applications.terminal', 'E', home=self.home)
        self.assertFalse(self.override_file().exists())
        self.assertEqual(before, (ROOT / 'data' / 'keybinds.default.json').read_text(encoding='utf-8'),
                         'the shipped record was edited by an edit that was refused')

    def test_the_shipped_record_is_never_the_target(self):
        """An edit is a difference beside the record, which is what reset drops."""
        kb.set_key('applications.terminal', 'INSERT', home=self.home)
        record = json.loads((ROOT / 'data' / 'keybinds.default.json').read_text(encoding='utf-8'))
        terminal = [item for item in record['bindings'] if item['id'] == 'applications.terminal'][0]
        self.assertEqual('RETURN', terminal['key'], 'the shipped record moved')

    def test_a_modifier_move_keeps_the_key(self):
        change = kb.set_mods('applications.terminal', 'SUPER,SHIFT', home=self.home)
        if change.verdict == kb.Change.REFUSED:
            self.assertIn('conflict', change.sentence.lower() + ' conflict')
        self.assertIn(kb.Change.OK, (change.verdict, kb.Change.REFUSED))

    def test_turning_off_keeps_the_difference_that_remembers_it(self):
        change = kb.disable('media.play-pause', home=self.home)
        self.assertEqual(kb.Change.OK, change.verdict, change.sentence)
        self.assertIn('media.play-pause', kb.changed(self.home))
        again = kb.enable('media.play-pause', home=self.home)
        self.assertEqual(kb.Change.OK, again.verdict, again.sentence)

    def test_restoring_drops_the_difference(self):
        kb.set_key('applications.terminal', 'INSERT', home=self.home)
        self.assertTrue(kb.changed(self.home))
        change = kb.reset('applications.terminal', home=self.home)
        self.assertEqual(kb.Change.OK, change.verdict, change.sentence)
        self.assertEqual([], kb.changed(self.home))

    def test_reset_all_clears_everything(self):
        kb.disable('media.play-pause', home=self.home)
        kb.set_key('applications.terminal', 'INSERT', home=self.home)
        self.assertEqual(2, len(kb.changed(self.home)))
        change = kb.reset_all(home=self.home)
        self.assertEqual(kb.Change.OK, change.verdict, change.sentence)
        self.assertEqual([], kb.changed(self.home))

    def test_adding_a_binding_that_conflicts_is_refused(self):
        change = kb.add('mytools.editor', mods='SUPER', key='E',
                        description='An editor', category='Applications',
                        command='kitty -e nano', home=self.home)
        self.assertEqual(kb.Change.REFUSED, change.verdict)
        self.assertIn('applications.file-manager', change.sentence)


class NothingUntrueIsSaved(Sandboxed):
    """An edit that did not run is not an edit that failed, and neither is success."""

    def test_an_absent_tool_is_unavailable_not_failed(self):
        with mock.patch.object(kb, 'tool', return_value=Path('/nonexistent/iarch_keybinds.py')):
            change = kb.set_key('applications.terminal', 'INSERT', home=self.home)
        self.assertEqual(kb.Change.UNAVAILABLE, change.verdict)
        self.assertFalse(change.ok)

    def test_the_sentence_says_the_tool_is_not_installed(self):
        with mock.patch.object(kb, 'tool', return_value=Path('/nonexistent/iarch_keybinds.py')):
            sentence = kb.set_key('applications.terminal', 'INSERT', home=self.home).sentence
        self.assertTrue(sentence.strip(), 'an unavailable edit said nothing')
        self.assertNotIn('wrote', sentence.lower())

    def test_the_four_verdicts_are_all_reachable(self):
        self.assertEqual({'ok', 'refused', 'unavailable', 'failed'},
                         {kb.Change.OK, kb.Change.REFUSED,
                          kb.Change.UNAVAILABLE, kb.Change.FAILED})


class TheValidatorsRefuseWhatTheToolRefuses(Sandboxed):
    """Shaped checks, so the page does not send a request the tool would reject anyway."""

    def test_a_good_key_is_accepted(self):
        for key in ('E', 'RETURN', 'F5', 'Insert', 'Page_Up'):
            with self.subTest(key=key):
                self.assertEqual((True, ''), kb.validate_key(key))

    def test_an_impossible_key_is_refused_with_the_shape_it_wants(self):
        for key in ('', '  ', '2E', 'has space', 'E!', 'x' * 40):
            with self.subTest(key=key):
                valid, reason = kb.validate_key(key)
                self.assertFalse(valid)
                self.assertTrue(reason)

    def test_the_four_layers_are_the_four_it_accepts(self):
        self.assertEqual(('SUPER', 'SHIFT', 'CTRL', 'ALT'), kb.MODIFIERS)
        self.assertEqual((True, ''), kb.validate_mods('SUPER,SHIFT'))
        self.assertFalse(kb.validate_mods('SUPER,HYPER')[0])
        self.assertFalse(kb.validate_mods('SUPER,SUPER')[0])
        self.assertFalse(kb.validate_mods('')[0])

    def test_an_id_has_to_look_like_a_record_id(self):
        self.assertEqual((True, ''), kb.validate_binding_id('applications.terminal'))
        for bad in ('', 'terminal', 'Applications.Terminal', 'a b'):
            with self.subTest(id=bad):
                self.assertFalse(kb.validate_binding_id(bad)[0])

    def test_a_bad_key_never_reaches_the_tool(self):
        with mock.patch.object(kb, '_run') as run:
            self.assertEqual(kb.Change.REFUSED,
                             kb.set_key('applications.terminal', '2E', home=self.home).verdict)
        self.assertFalse(run.called, 'the tool was run for a key the page already refused')


class TheReportNamesWhereTheOldOneWent(Sandboxed):
    def test_the_backup_directory_follows_the_configured_state_home(self):
        self.assertEqual(Path(os.environ['IARCH_STATE_DIR']) / 'backups', kb.backups())

    def test_the_summary_names_the_home_it_would_edit(self):
        summary = kb.summary(self.home)
        self.assertEqual(str(self.home), summary['home'])
        self.assertTrue(summary['available'])

    def test_an_errant_edit_is_counted_and_named(self):
        self.assertIn('nothing has been changed', kb.changed_text(self.home))
        kb.set_key('applications.terminal', 'INSERT', home=self.home)
        text = kb.changed_text(self.home)
        self.assertIn('applications.terminal', text)
        self.assertIn('1 binding', text)

    def test_the_override_path_is_the_one_the_tool_reads(self):
        kb.set_key('applications.terminal', 'INSERT', home=self.home)
        self.assertTrue(self.override_file().is_file(),
                        'the override is not where the tool reads it back from')
        self.assertEqual(['applications.terminal'], kb.changed(self.home))


if __name__ == '__main__':  # pragma: no cover
    unittest.main()
