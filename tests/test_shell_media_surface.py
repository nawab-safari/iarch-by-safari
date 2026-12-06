# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The media dock and the media card.

Purpose
    Part 3 asks for a dock with cover art and a glow, a control pill, a centred
    "00:55 / 03:13" readout, the spectrum behind the controls and side chips —
    plus the compact media card. The dock slides up when playback starts and hides
    when idle, so its visibility is a rule, not a timer buried in a MouseArea.

Inputs
    `iarch/shell/surfaces/media/` (the dock and `media_format.js`) and the existing
    `iarch/shell/services/MediaCard.qml`. Node for the arithmetic, a PySide6 engine
    for the QML; each skips with its own reason.

Outputs
    Assertions. The one worth keeping is the readout: the pack names the format
    "00:55 / 03:13", and a length of zero must not print "00:55 / --:--" because a
    stream with no duration is not a track that ended.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests import test_shell_qml_engine as qml_engine  # noqa: E402

MEDIA = ROOT / 'iarch/shell/surfaces/media'
FORMAT = MEDIA / 'media_format.js'
HARNESS = 'MediaHarness.qml'


def node() -> str:
    found = shutil.which('node')
    if found is None:
        raise unittest.SkipTest('node is not installed')
    return found


def call(expression: str):
    script = f'const f = require({json.dumps(str(FORMAT))}); console.log(JSON.stringify(f.{expression}));'
    result = subprocess.run([node(), '-e', script], capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


class TheClockIsTheFormatThePackAsksFor(unittest.TestCase):
    def test_minutes_and_seconds_are_both_padded(self):
        self.assertEqual('00:55', call('clock(55)'))
        self.assertEqual('03:13', call('clock(193)'))
        self.assertEqual('00:05', call('clock(5)'))

    def test_past_an_hour_roles_over_rather_than_printing_75_minutes(self):
        self.assertEqual('1:15:00', call('clock(4500)'))
        self.assertEqual('10:00:00', call('clock(36000)'))

    def test_an_unknown_length_is_unknown_not_zero(self):
        for value in ('-1', 'null', 'undefined', 'NaN', '"55"'):
            with self.subTest(value=value):
                self.assertEqual('--:--', call(f'clock({value})'))

    def test_the_pair_matches_the_pack_exactly(self):
        self.assertEqual('00:55 / 03:13', call('pair(55, 193)'))
        # A live stream has no length: the position alone, with no dangling separator.
        self.assertEqual('00:55', call('pair(55, 0)'))
        self.assertEqual('00:55', call('pair(55, null)'))

    def test_a_long_track_keeps_its_hour_on_both_sides(self):
        """An earlier version dropped the hour from the right-hand side: "1:15:00 / 15:00"."""
        self.assertEqual('1:15:00 / 1:15:00', call('pair(4500, 4500)'))


class TheVisibilityRuleIsArithmetic(unittest.TestCase):
    def test_playing_always_shows_it(self):
        self.assertTrue(call('visible(true, 0, 0, 8000)'))

    def test_a_pause_lingers_then_hides(self):
        self.assertTrue(call('visible(false, 1000, 2000, 8000)'))
        self.assertFalse(call('visible(false, 1000, 9500, 8000)'))

    def test_asking_for_it_shows_it(self):
        """A person may open the dock with nothing playing, before starting something."""
        self.assertTrue(call('visible(false, 1000, 1000, 8000)'))

    def test_the_default_matches_the_constant(self):
        self.assertEqual(call('IDLE_MS'), 8000)
        self.assertEqual(call('visible(false, 0, 7999)'), call('visible(false, 0, 7999, 8000)'))


class TheSeekIsBounded(unittest.TestCase):
    def test_an_in_range_seek_is_returned_unchanged(self):
        self.assertEqual(10, call('seekTarget(10, 100)'))
        self.assertEqual(100, call('seekTarget(100, 100)'))

    def test_a_seek_past_the_end_is_refused_not_clamped(self):
        """Clamping would report success for a seek that did not happen."""
        self.assertIsNone(call('seekTarget(500, 100)'))

    def test_a_seek_on_a_stream_with_no_length_is_refused(self):
        self.assertIsNone(call('seekTarget(10, 0)'))
        self.assertIsNone(call('seekTarget(10, null)'))

    def test_a_negative_or_non_numeric_seek_is_refused(self):
        for value in ('-1', 'NaN', '"10"', 'null'):
            with self.subTest(value=value):
                self.assertIsNone(call(f'seekTarget({value}, 100)'))


class TheDockIsPure(unittest.TestCase):
    def test_no_shell_import_no_colour_no_oversize_file(self):
        for path in sorted(MEDIA.iterdir()):
            if path.suffix not in ('.qml', '.js'):
                continue
            with self.subTest(path=path.name):
                text = path.read_text(encoding='utf-8')
                self.assertNotIn('import Quickshell', text)
                self.assertNotRegex(text, r'"#[0-9a-fA-F]{3,8}"')
                self.assertLess(len(text.splitlines()), 400)
                self.assertIn('Copyright (C) 2026 Safari', text)

    def test_the_dock_reads_no_file_and_fetches_no_art(self):
        """Cover art is a local file URL through CoverArt; nothing here goes to the network."""
        text = (MEDIA / 'PureMediaDock.qml').read_text(encoding='utf-8')
        self.assertNotIn('http://', text)
        self.assertNotIn('https://', text)
        self.assertNotIn('XMLHttpRequest', text)

    def test_the_spectrum_is_full_width_behind_the_controls(self):
        text = (MEDIA / 'PureMediaDock.qml').read_text(encoding='utf-8')
        block = text[text.index('C.Spectrum'):text.index('Row {')]
        self.assertIn('anchors.left: parent.left', block)
        self.assertIn('anchors.right: parent.right', block)
        # Declared before the content row, so it paints behind it.
        self.assertLess(text.index('C.Spectrum'), text.index('Row {\n            id: content'))


class TheDockBuildsOffscreen(unittest.TestCase):
    def setUp(self):
        if qml_engine.ENGINE_UNAVAILABLE:
            self.skipTest(qml_engine.ENGINE_UNAVAILABLE)

    def run_harness(self, function: str):
        command = [sys.executable, '-c', qml_engine.DRIVER, str(qml_engine.STUBS),
                   str(qml_engine.HARNESSES / HARNESS), function]
        result = subprocess.run(command, capture_output=True, text=True,
                                env=qml_engine.engine_environment(), timeout=180)
        lines = [line for line in result.stdout.splitlines() if line.startswith('{')]
        for noise in ('TypeError:', 'ReferenceError:', 'is not a function'):
            self.assertNotIn(noise, result.stderr, result.stderr)
        self.assertTrue(lines, result.stdout + result.stderr)
        return json.loads(lines[-1])

    def assert_ok(self, function: str):
        payload = self.run_harness(function)
        self.assertEqual('ok', payload.get('result'), payload.get('call_error'))

    def test_the_readout_is_the_one_the_pack_names(self):
        self.assert_ok('readoutFormat')

    def test_a_stream_shows_its_position_alone(self):
        self.assert_ok('streamHasNoLength')

    def test_controls_report_intent_and_nothing_else(self):
        self.assert_ok('controlsReportIntent')

    def test_nothing_playing_is_a_drawable_state(self):
        self.assert_ok('idleBuilds')

    def test_the_spectrum_passes_through_and_absent_is_fine(self):
        self.assert_ok('spectrumSamples')

    def test_the_compact_media_card_still_builds(self):
        self.assert_ok('cardBuilds')

    def test_the_visibility_rule_holds_in_the_engine(self):
        self.assert_ok('visibilityRule')

    def test_seek_bounds_hold_in_the_engine(self):
        self.assert_ok('seekBounds')


if __name__ == '__main__':
    unittest.main()
