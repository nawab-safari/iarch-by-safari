# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""What the lock screen shows about the person, and the renderer that emits it.

Purpose
    Part 3 asks for an avatar or initials, a large clock, a date, a password field
    with a shake on error, an optional media line and a notification count. The
    fallback decision (D-T3-04) makes hyprlock the lock surface, so most of that is
    the existing `render_hyprlock.py` — this module is about the two things it had
    no answer for: the date (there is no `$DATE` substitution) and the identity
    (a file path that must already exist, and initials that must not be nonsense).

Inputs
    `iarch/lib/lock_identity.py` and `iarch/cli/render_hyprlock.py`.

Outputs
    Assertions. The sharp ones are that an avatar path outside the home directory is
    never emitted, and that the renderer's own `--check` still passes after the
    change — a stale shipped file is how a generated config starts lying.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from iarch.lib import lock_identity  # noqa: E402
from iarch.cli import render_hyprlock  # noqa: E402


class InitialsAreAnAbbreviation(unittest.TestCase):
    def test_two_words_give_two_letters(self):
        self.assertEqual('AL', lock_identity.initials('Ada Lovelace'))

    def test_one_word_gives_one_letter(self):
        self.assertEqual('A', lock_identity.initials('ada'))

    def test_punctuation_is_dropped_rather_than_shown(self):
        self.assertEqual('', lock_identity.initials('###'))
        self.assertEqual('X', lock_identity.initials('### x'))
        self.assertEqual('ZA', lock_identity.initials('Zoe-Q. Ann'))

    def test_an_empty_name_gives_nothing(self):
        for value in ('', '   ', None, 42):
            with self.subTest(value=value):
                self.assertEqual('', lock_identity.initials(value))

    def test_never_more_than_two_characters(self):
        self.assertEqual('ABC'[:2], lock_identity.initials('a b c d e f'))


class AnAvatarMustBeALocalUsableImage(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        os.makedirs(os.path.join(self.home.name, '.config/iarch'), exist_ok=True)

    def tearDown(self):
        self.home.cleanup()

    def write(self, relative, content=b'x'):
        path = os.path.join(self.home.name, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as handle:
            handle.write(content)
        return path

    def test_a_png_in_the_expected_place_is_found(self):
        self.write('.config/iarch/avatar.png')
        found = lock_identity.find_avatar(self.home.name)
        self.assertEqual(os.path.join(self.home.name, '.config/iarch/avatar.png'), found)

    def test_no_avatar_is_none_not_an_error(self):
        self.assertIsNone(lock_identity.find_avatar(self.home.name))

    def test_an_unsupported_extension_is_refused(self):
        """hyprlock renders nothing for a gif, so passing one through is a silent blank."""
        self.write('.config/iarch/avatar.gif')
        self.assertIsNone(lock_identity.find_avatar(self.home.name))

    def test_a_symlink_out_of_the_home_directory_is_refused(self):
        outside = tempfile.NamedTemporaryFile(suffix='.png', delete=False)
        outside.write(b'x')
        outside.close()
        try:
            os.symlink(outside.name, os.path.join(self.home.name, '.config/iarch/avatar.png'))
            self.assertIsNone(lock_identity.find_avatar(self.home.name))
        finally:
            os.unlink(outside.name)

    def test_a_directory_named_like_an_avatar_is_refused(self):
        os.makedirs(os.path.join(self.home.name, '.config/iarch/avatar.png'), exist_ok=True)
        self.assertIsNone(lock_identity.find_avatar(self.home.name))

    def test_a_missing_home_is_not_an_error(self):
        self.assertIsNone(lock_identity.find_avatar('/nonexistent-home-for-a-test'))
        self.assertIsNone(lock_identity.find_avatar(''))

    def test_the_report_names_the_file_not_its_path(self):
        path = self.write('.config/iarch/avatar.png')
        text = lock_identity.describe(lock_identity.identity(self.home.name, 'ada'))
        self.assertEqual('avatar: avatar.png', text)
        self.assertNotIn(os.path.dirname(path), text)


class TheRendererDrawsTheDateAndTheIdentity(unittest.TestCase):
    def setUp(self):
        self.tokens = render_hyprlock.load_tokens()
        self.preset = render_hyprlock.load_preset(render_hyprlock.DEFAULT_PRESET)

    def render(self, home='', user=''):
        return render_hyprlock.render_document(self.tokens, self.preset, 'frosted', {},
                                               home=home, user=user)

    def test_the_date_is_the_only_command_and_it_terminates(self):
        doc = self.render()
        commands = [label['text'] for label in doc['label'] if label['text'].startswith('cmd[')]
        self.assertEqual(1, len(commands), commands)
        self.assertIn('date', commands[0])
        self.assertIn('update:60000', commands[0])
        # No other label spawns anything: $TIME and $DESC are hyprlock's own.
        others = [label['text'] for label in doc['label'] if not label['text'].startswith('cmd[')]
        for text in others:
            with self.subTest(text=text):
                self.assertNotIn('cmd[', text)

    def test_the_rendered_document_still_validates_against_the_record(self):
        surface = __import__('json').load(open(ROOT / 'data/design/hyprlock.json', encoding='utf-8'))
        self.assertEqual([], render_hyprlock.validate(self.render(), surface))

    def test_with_no_identity_there_is_no_image_widget_and_no_initials(self):
        doc = self.render()
        self.assertNotIn('image', doc)
        self.assertEqual('$TIME', doc['label'][0]['text'])

    def test_initials_replace_the_empty_avatar(self):
        doc = self.render(home='/nonexistent', user='ada lovelace')
        self.assertNotIn('image', doc)
        self.assertEqual('AL', doc['label'][0]['text'])

    def test_an_avatar_moves_the_clock_down_rather_than_overlapping_it(self):
        with tempfile.TemporaryDirectory() as home:
            os.makedirs(os.path.join(home, '.config/iarch'))
            with open(os.path.join(home, '.config/iarch/avatar.png'), 'wb') as handle:
                handle.write(b'x')
            doc = self.render(home=home, user='ada')
        self.assertIn('image', doc)
        self.assertEqual('$TIME', doc['label'][0]['text'])
        clock_y = int(doc['label'][0]['position'].split(',')[1])
        self.assertGreater(clock_y, render_hyprlock.CLOCK_OFFSET_Y)

    def test_the_shipped_files_match_a_fresh_render(self):
        """A generated config that is not regenerated is the failure mode this guards."""
        result = subprocess.run([sys.executable, str(ROOT / 'iarch/cli/render_hyprlock.py'), '--check'],
                                capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
