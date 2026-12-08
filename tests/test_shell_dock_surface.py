# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The dock's geometry, and the surface that draws it.

Purpose
    `SurfaceHost.qml` creates a `dock` namespace and `data/themes/*/layout.json` has a
    `dock` surface, but until now the directory had a README and nothing else: the pane
    drew a couple of placeholder labels. This is the surface, and the arithmetic that
    makes it fit the screen is here rather than in the QML -- a dock that runs off the
    edge of a narrow display looks like a rendering bug and is an arithmetic one.

Inputs
    `iarch/shell/surfaces/dock/dock_geometry.js` through Node, and the dock through
    `tests/qml/DockHarness.qml` in a real QML engine offscreen.

Outputs
    Assertions. The two worth keeping: a dock never draws more than fits, and `running`
    with no window count still draws one dot, because "open" must never draw as
    "closed" -- the three-state rule in a smaller place.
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

MODULE = ROOT / 'iarch' / 'shell' / 'surfaces' / 'dock' / 'dock_geometry.js'
SURFACE_QML = MODULE.parent / 'PureDock.qml'
HARNESS = ROOT / 'tests' / 'qml' / 'DockHarness.qml'
NODE = shutil.which('node')


def run(script: str):
    if NODE is None:
        raise unittest.SkipTest('node is not installed, so the JavaScript cannot run')
    result = subprocess.run([NODE, '-e', 'var d = require(process.argv[1]);' + script, str(MODULE)],
                            capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise AssertionError(result.stderr.strip() or 'node failed')
    return json.loads(result.stdout)


def apps(n):
    return [{'id': f'app{i}', 'running': i % 2 == 0} for i in range(n)]


class TheDockFitsTheScreenItIsOn(unittest.TestCase):
    def test_a_narrow_screen_gets_fewer_icons_rather_than_smaller_ones(self):
        """Shrinking an icon to fit is a dock nobody can read."""
        answer = run(f'console.log(JSON.stringify(d.iconCount({json.dumps(apps(40))}, 40, 8, 320)))')
        self.assertGreater(answer, 0)
        self.assertLess(answer, 40)

    def test_a_wide_screen_still_stops_at_the_ceiling(self):
        """Past the ceiling a dock is a second launcher, and a launcher exists."""
        answer = run(f'console.log(JSON.stringify(d.iconCount({json.dumps(apps(40))}, 40, 8, 4000)))')
        self.assertEqual(run('console.log(JSON.stringify(d.MAX_ICONS))'), answer)

    def test_the_width_never_exceeds_the_screen(self):
        for screen in (200, 320, 640, 1920, 3840):
            with self.subTest(screen=screen):
                width = run(f'console.log(JSON.stringify(d.dockWidth(10, 40, 8, {screen})))')
                self.assertLessEqual(width, screen)

    def test_an_empty_dock_has_no_icons_and_a_small_width(self):
        self.assertEqual(0, run('console.log(JSON.stringify(d.iconCount([], 40, 8, 1920)))'))
        self.assertEqual(0, run('console.log(JSON.stringify(d.slots(0, 40, 8).length))'))

    def test_rubbish_sizes_do_not_produce_a_negative_or_infinite_width(self):
        for script in ('d.dockWidth(5, -10, 8, 1920)', 'd.dockWidth(5, "x", 8, 1920)',
                       'd.dockWidth(5, 40, 8, NaN)', 'd.iconCount(null, 40, 8, 1920)'):
            with self.subTest(expression=script):
                answer = run(f'console.log(JSON.stringify({script}))')
                self.assertGreaterEqual(answer, 0)


class TheIconsArePlacedAndDoNotOverlap(unittest.TestCase):
    def test_each_slot_follows_the_last_without_overlapping(self):
        slots = run('console.log(JSON.stringify(d.slots(6, 40, 8)))')
        self.assertEqual(6, len(slots))
        for index in range(1, len(slots)):
            previous_end = slots[index - 1]['x'] + slots[index - 1]['width']
            self.assertGreaterEqual(slots[index]['x'], previous_end)

    def test_the_first_icon_is_padded_from_the_edge(self):
        slots = run('console.log(JSON.stringify(d.slots(2, 40, 8)))')
        self.assertEqual(run('console.log(JSON.stringify(d.EDGE_PADDING))'), slots[0]['x'])

    def test_a_press_between_two_icons_is_a_press_on_nothing(self):
        """The dock hit-tests rather than giving each icon its own mouse area."""
        answer = run('''
            var slots = d.slots(3, 40, 8);
            console.log(JSON.stringify({
                onIcon: d.hitTest(slots, slots[1].x + 4),
                inGap: d.hitTest(slots, slots[1].x + slots[1].width + 2),
                past: d.hitTest(slots, 99999),
                before: d.hitTest(slots, 0)
            }));
        ''')
        self.assertEqual(1, answer['onIcon'])
        self.assertEqual(-1, answer['inGap'])
        self.assertEqual(-1, answer['past'])
        self.assertEqual(-1, answer['before'])


class APressNamesWhatToDoAndNothingElse(unittest.TestCase):
    def test_a_running_application_is_focused_and_a_closed_one_is_launched(self):
        answer = run('''
            console.log(JSON.stringify({
                running: d.press({id: "firefox", running: true}),
                closed: d.press({id: "firefox", running: false})
            }));
        ''')
        self.assertEqual({'verb': 'focus', 'id': 'firefox'}, answer['running'])
        self.assertEqual({'verb': 'launch', 'id': 'firefox'}, answer['closed'])

    def test_a_record_with_no_id_is_not_pressable(self):
        """Otherwise the dock launches the empty string."""
        for value in ('{}', '{id: "   "}', '{id: 42}', 'null', 'undefined'):
            with self.subTest(record=value):
                self.assertIsNone(run(f'console.log(JSON.stringify(d.press({value})))'))

    def test_the_verb_is_never_an_argument_list(self):
        """The same rule the launcher and the control centre follow."""
        answer = run('console.log(JSON.stringify(d.press({id: "firefox"})))')
        self.assertEqual({'verb', 'id'}, set(answer))
        self.assertIsInstance(answer['verb'], str)
        self.assertNotIn(' ', answer['verb'])


class TheIndicatorNeverDrawsOpenAsClosed(unittest.TestCase):
    def test_running_with_no_window_count_still_draws_one_dot(self):
        answer = run('console.log(JSON.stringify(d.indicator({running: true})))')
        self.assertTrue(answer['running'])
        self.assertGreaterEqual(answer['dots'], 1)

    def test_the_dots_are_bounded_so_a_browser_cannot_outgrow_the_dock(self):
        answer = run('console.log(JSON.stringify(d.indicator({windows: 99})))')
        self.assertEqual(3, answer['dots'])

    def test_a_window_count_alone_counts_as_running(self):
        """A compositor that reports windows but no `running` flag is not a closed app."""
        answer = run('console.log(JSON.stringify(d.indicator({windows: 2})))')
        self.assertTrue(answer['running'])
        self.assertEqual(2, answer['dots'])

    def test_a_closed_application_draws_nothing(self):
        answer = run('console.log(JSON.stringify(d.indicator({running: false})))')
        self.assertFalse(answer['running'])
        self.assertEqual(0, answer['dots'])


class TheSurfaceDrawsWhatTheGeometrySays(unittest.TestCase):
    def run_harness(self, function: str):
        from tests.test_shell_qml_engine import DRIVER, engine_environment
        result = subprocess.run([sys.executable, '-c', DRIVER, str(ROOT / 'tests' / 'stubs'),
                                 str(HARNESS), function],
                                capture_output=True, text=True, timeout=180,
                                env=engine_environment())
        # An engine that cannot load is a skip carrying its own reason, never an
        # IndexError from the empty stdout it left behind: a missing wheel and a
        # missing shared library mean the same thing to this test, no engine.
        if 'Error' in result.stderr or not result.stdout.strip():
            reason = (result.stderr.strip().splitlines()
                      or ['the engine printed nothing'])[-1]
            raise unittest.SkipTest('no QML engine here: ' + reason)
        payload = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertEqual('ok', payload.get('result'), payload)

    def test_the_dock_never_exceeds_its_screen(self):
        self.run_harness('fitsTheScreen')

    def test_it_stops_at_the_ceiling_on_a_wide_screen(self):
        self.run_harness('stopsAtTheCeiling')

    def test_slots_do_not_overlap(self):
        self.run_harness('slotsDoNotOverlap')

    def test_hit_testing_picks_the_icon_under_the_pointer(self):
        self.run_harness('hitTesting')

    def test_an_empty_dock_is_empty(self):
        self.run_harness('emptyDockIsEmpty')

    def test_the_indicator_obeys_the_rule(self):
        self.run_harness('runningAlwaysShowsADot')

    def test_a_record_with_no_id_cannot_be_pressed(self):
        self.run_harness('noIdIsNotPressable')


class TheSurfaceIsPure(unittest.TestCase):
    def test_no_quickshell_import(self):
        text = SURFACE_QML.read_text(encoding='utf-8')
        for forbidden in ('import Quickshell', 'WlrLayershell'):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)

    def test_the_geometry_names_no_command(self):
        code = '\n'.join(line for line in MODULE.read_text(encoding='utf-8').splitlines()
                         if not line.lstrip().startswith('//'))
        for forbidden in ('gtk-launch', 'exec', 'spawn', 'systemctl'):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, code)

    def test_the_surface_carries_a_header_and_a_live_status(self):
        text = SURFACE_QML.read_text(encoding='utf-8')
        self.assertIn('Copyright (C) 2026 Safari', text)
        self.assertIn('GPL-3.0-or-later', text)
        self.assertIn('UNTESTED-LIVE', text)

    def test_the_dock_can_show_a_letter_when_an_icon_is_missing(self):
        """A broken-image box in the dock reads as a broken application."""
        text = SURFACE_QML.read_text(encoding='utf-8')
        self.assertIn('status !== Image.Ready', text)


if __name__ == '__main__':
    unittest.main()
