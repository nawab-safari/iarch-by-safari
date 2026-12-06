# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The OSD, the colour picker and the screenshot confirmation.

Purpose
    Part 3 asks for one small popup family — volume, brightness, microphone, caps
    lock, keyboard layout — plus a colour picker with a magnifier lens and a
    screenshot toast. They share one surface and one dismissal rule. The bugs worth
    guarding are the ones a shared surface invites: a gauge drawn for a message, two
    popups fighting, and a word-shaped value coerced into a fraction.

Inputs
    `iarch/shell/surfaces/osd/`, `iarch/lib/capture_args.py` and the real
    `shell_launcher.py` helper.

Outputs
    Assertions. The sharp one is caps lock: it is a boolean, and treating it as a
    0..1 fraction made "on" render as "off" and made the sticky timer unable to see
    it change.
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
from iarch.lib import capture_args  # noqa: E402

OSD = ROOT / 'iarch/shell/surfaces/osd'
STATE = OSD / 'osd_state.js'
HELPER = ROOT / 'iarch/cli/shell_launcher.py'
HARNESS = 'OsdHarness.qml'


def node() -> str:
    found = shutil.which('node')
    if found is None:
        raise unittest.SkipTest('node is not installed')
    return found


def call(expression: str):
    """Evaluate one expression with the module in scope.

    The module is bound as `s` *and* its functions are hoisted into the script
    scope, because a test that writes `describe(show(...))` is clearer than one
    that writes `s.describe(s.show(...))` six times -- and the first version of this
    helper silently prefixed only the outermost name.
    """
    script = (f'const s = require({json.dumps(str(STATE))});'
              'Object.assign(globalThis, s);'
              f'console.log(JSON.stringify({expression}));')
    result = subprocess.run([node(), '-e', script], capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


def helper(request: dict) -> dict:
    result = subprocess.run([sys.executable, str(HELPER)], input=json.dumps(request),
                            capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


class CapsLockIsAWordNotAFraction(unittest.TestCase):
    """The bug this class was written for: `true` clamped to 1, compared to 0.5."""

    def test_on_says_on(self):
        self.assertEqual('Caps Lock on', call('describe(show(null, "caps-lock", true, 0, ""))'))

    def test_off_says_off(self):
        self.assertEqual('Caps Lock off', call('describe(show(null, "caps-lock", false, 0, ""))'))

    def test_turning_it_off_restarts_the_clock(self):
        first = call('show(null, "caps-lock", true, 1000, "")')
        script = (f'const s = require({json.dumps(str(STATE))});'
                  f'const first = {json.dumps(first)};'
                  'console.log(JSON.stringify({'
                  ' same: s.show(first, "caps-lock", true, 5000, "").shownAt,'
                  ' flipped: s.show(first, "caps-lock", false, 5000, "").shownAt }));')
        result = subprocess.run([node(), '-e', script], capture_output=True, text=True, timeout=60)
        payload = json.loads(result.stdout)
        self.assertEqual(1000, payload['same'], 'repeating a sticky message restarted its clock')
        self.assertEqual(5000, payload['flipped'], 'changing it did not restart the clock')

    def test_truth_accepts_the_values_the_adapter_could_hand_over(self):
        self.assertEqual(1, call('truth(true)'))
        self.assertEqual(0, call('truth(false)'))
        self.assertEqual(1, call('truth(1)'))
        self.assertEqual(0, call('truth(0)'))
        self.assertEqual(0, call('truth("true")'))


class TheGaugeOnlyAppearsWhereAFractionMeansSomething(unittest.TestCase):
    def test_volumes_and_brightness_carry_a_gauge(self):
        for kind in ('volume', 'microphone', 'brightness'):
            with self.subTest(kind=kind):
                self.assertIsNotNone(call(f'gauge(show(null, "{kind}", 0.4, 0, ""))'))

    def test_messages_carry_none(self):
        for kind in ('caps-lock', 'layout', 'colour', 'screenshot'):
            with self.subTest(kind=kind):
                self.assertIsNone(call(f'gauge(show(null, "{kind}", 0.4, 0, ""))'))

    def test_an_out_of_range_value_is_clamped_rather_than_overflowing(self):
        self.assertEqual(1, call('fraction(1.8)'))
        self.assertEqual(0, call('fraction(-0.2)'))
        self.assertEqual(0, call('fraction(NaN)'))
        self.assertEqual(0, call('fraction("0.5")'))

    def test_a_percentage_reads_the_way_the_number_is_checked(self):
        self.assertEqual('Volume 55%', call('describe(show(null, "volume", 0.55, 0, ""))'))
        self.assertEqual('Brightness 100%', call('describe(show(null, "brightness", 1, 0, ""))'))


class OnePopupAtATime(unittest.TestCase):
    def test_every_kind_has_a_duration(self):
        kinds = call('KINDS')
        for kind in kinds:
            with self.subTest(kind=kind):
                self.assertGreater(call(f'duration("{kind}")'), 0)

    def test_a_confirmation_stays_longer_than_a_glance(self):
        self.assertGreater(call('duration("screenshot")'), call('duration("volume")'))
        self.assertGreater(call('duration("colour")'), call('duration("volume")'))

    def test_an_unknown_kind_is_refused(self):
        self.assertIsNone(call('show(null, "coffee", 0.5, 0, "")'))

    def test_a_replacement_takes_over(self):
        volume = call('show(null, "volume", 0.5, 1000, "")')
        script = (f'const s = require({json.dumps(str(STATE))});'
                  f'const volume = {json.dumps(volume)};'
                  'const layout = s.show(volume, "layout", 0, 1100, "US");'
                  'console.log(JSON.stringify({kind: layout.kind, shownAt: layout.shownAt, text: s.describe(layout)}));')
        payload = json.loads(subprocess.run([node(), '-e', script], capture_output=True, text=True, timeout=60).stdout)
        self.assertEqual('layout', payload['kind'])
        self.assertEqual(1100, payload['shownAt'])
        self.assertEqual('US', payload['text'])


class TheColourPickerIsAListNotAString(unittest.TestCase):
    def test_the_lens_is_never_disabled_and_the_output_is_never_coloured(self):
        command = capture_args.colour_pick()
        self.assertIn('-n', command, 'coloured output would put escape codes in a JSON response')
        self.assertNotIn('-z', command, 'disabling the zoom lens removes the magnifier Part 3 asks for')
        self.assertEqual('hyprpicker', command[0])

    def test_the_format_is_one_of_the_five_the_manual_lists(self):
        for format_name in capture_args.COLOUR_FORMATS:
            with self.subTest(format_name=format_name):
                self.assertIn(format_name, capture_args.colour_pick(format_name))
        with self.assertRaises(ValueError):
            capture_args.colour_pick('pantone')

    def test_the_result_must_be_a_full_hex_colour(self):
        self.assertEqual('#A1B2C3', capture_args.parse_colour('#a1b2c3\n'))
        for bad in ('#abc', 'red', 'rgb(1,2,3)', '', '  ', '#A1B2C3\n#FFFFFF'):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    capture_args.parse_colour(bad)

    def test_the_helper_builds_the_same_command(self):
        payload = helper({'action': 'colour-pick', 'format': 'hsl'})
        self.assertEqual(list(capture_args.colour_pick('hsl')), payload['command'])


class TheScreenshotToastSaysWhere(unittest.TestCase):
    def test_a_path_inside_the_screenshot_directory_is_named_not_quoted(self):
        directory = capture_args.screenshot_dir()
        message = capture_args.screenshot_message(directory + '/Screenshot-1.png')
        self.assertIn('Screenshot-1.png', message)

    def test_an_arbitrary_path_is_quoted_rather_than_called_saved(self):
        message = capture_args.screenshot_message('/tmp/elsewhere.png')
        self.assertTrue(message.startswith('Saved: '), message)

    def test_a_newline_or_an_empty_path_is_refused(self):
        for bad in ('', '   ', '/tmp/a\nb.png', '/tmp/' + 'x' * 600):
            with self.subTest(length=len(bad)):
                with self.assertRaises(ValueError):
                    capture_args.screenshot_message(bad)


class TheOsdIsPure(unittest.TestCase):
    def test_no_shell_import_no_colour_no_oversize_file(self):
        for path in sorted(OSD.iterdir()):
            if path.suffix not in ('.qml', '.js'):
                continue
            with self.subTest(path=path.name):
                text = path.read_text(encoding='utf-8')
                self.assertNotIn('import Quickshell', text)
                self.assertNotRegex(text, r'"#[0-9a-fA-F]{3,8}"')
                self.assertLess(len(text.splitlines()), 400)
                self.assertIn('Copyright (C) 2026 Safari', text)

    def test_the_view_owns_no_timer(self):
        """Five Timers would drift out of step; the adapter's clock decides."""
        text = (OSD / 'PureOsd.qml').read_text(encoding='utf-8')
        self.assertNotIn('Timer {', text)
        self.assertNotIn('interval:', text)


class TheOsdBuildsOffscreen(unittest.TestCase):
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

    def test_every_kind_builds(self):
        self.assert_ok('everyKindBuilds')

    def test_the_gauge_appears_only_where_meaningful(self):
        self.assert_ok('gaugeOnlyWhereMeaningful')

    def test_volume_reads_as_a_percentage(self):
        self.assert_ok('volumeReadsAsPercent')

    def test_caps_lock_is_a_word(self):
        self.assert_ok('capsLockIsAWord')

    def test_it_hides_after_its_own_duration(self):
        self.assert_ok('hidesAfterItsDuration')

    def test_a_sticky_message_does_not_restart(self):
        self.assert_ok('stickyDoesNotRestart')

    def test_one_popup_replaces_another(self):
        self.assert_ok('oneAtATime')

    def test_fractions_are_clamped(self):
        self.assert_ok('fractionsAreClamped')

    def test_an_unknown_kind_is_refused(self):
        self.assert_ok('unknownKindRefused')


if __name__ == '__main__':
    unittest.main()
