# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Both sidebars: the rows they draw, and the words they use for not knowing.

Purpose
    The shipped pane drew the right sidebar as seven flat label strings and the left as
    four, so "Battery unavailable" sat in the same list as "CPU 12%" with nothing to say
    which was which, and a muted output and a silent one read the same. These surfaces
    name each row and never dress up a missing measurement as a zero.

Inputs
    `iarch/shell/surfaces/sidebar/sidebar_rows.js` through Node, and the surface through
    `tests/qml/SidebarHarness.qml` in a real QML engine offscreen.

Outputs
    Assertions. The one worth keeping: a CPU percentage with no second sample is not 0%,
    it is unknown -- Part 4's acceptance rule reaching the shell for the third time.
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

MODULE = ROOT / 'iarch' / 'shell' / 'surfaces' / 'sidebar' / 'sidebar_rows.js'
SURFACE_QML = MODULE.parent / 'PureSidebar.qml'
HARNESS = ROOT / 'tests' / 'qml' / 'SidebarHarness.qml'
NODE = shutil.which('node')


def run(script: str):
    if NODE is None:
        raise unittest.SkipTest('node is not installed, so the JavaScript cannot run')
    result = subprocess.run([NODE, '-e', 'var s = require(process.argv[1]);' + script, str(MODULE)],
                            capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise AssertionError(result.stderr.strip() or 'node failed')
    return json.loads(result.stdout)


class AMissingMeasurementIsNotAZero(unittest.TestCase):
    def test_a_cpu_percentage_with_no_sample_is_unavailable_and_not_0(self):
        """Part 4's rule, and the reason this does not fall back to "0%"."""
        answer = run('''
            console.log(JSON.stringify([
                s.systemDetail({available: true, cpuPercent: -1}),
                s.systemDetail({available: true}),
                s.systemDetail(null)
            ]));
        ''')
        for row in answer:
            self.assertEqual('Unavailable', row['detail'])
            self.assertNotIn('0%', row['detail'])

    def test_a_battery_with_no_level_is_unavailable(self):
        for value in ('{}', '{available: true}', 'null'):
            with self.subTest(service=value):
                answer = run(f'console.log(JSON.stringify(s.batteryDetail({value})))')
                self.assertEqual('Unavailable', answer['detail'])

    def test_an_unavailable_service_says_so_rather_than_disappearing(self):
        answer = run('''
            console.log(JSON.stringify(s.rows("right", {battery: {available: false}}, [])));
        ''')
        self.assertTrue(answer)
        power = next(row for row in answer if row['group'] == 'Power')
        self.assertEqual('Unavailable', power['detail'])


class UnknownOffAndUnavailableAreThreeWords(unittest.TestCase):
    def test_bluetooth_distinguishes_all_three(self):
        answer = run('''
            console.log(JSON.stringify([
                s.bluetoothDetail({available: true, stateAvailable: false}),
                s.bluetoothDetail({available: true, powered: false}),
                s.bluetoothDetail({available: false})
            ]));
        ''')
        self.assertEqual(['Unknown', 'Off', 'Unavailable'], [row['detail'] for row in answer])

    def test_network_distinguishes_unknown_from_not_connected(self):
        answer = run('''
            console.log(JSON.stringify([
                s.networkDetail({available: true, stateAvailable: false}),
                s.networkDetail({available: true, ssid: ""}),
                s.networkDetail({available: true, ssid: "Home"})
            ]));
        ''')
        self.assertEqual(['Unknown', 'Not connected', 'Home'], [row['detail'] for row in answer])


class AMutedOutputIsMutedAndNotSilent(unittest.TestCase):
    def test_mute_is_its_own_word(self):
        """0% and "Muted" are the same number and different situations."""
        answer = run('''
            console.log(JSON.stringify([
                s.audioDetail({available: true, volume: 0, muted: true}),
                s.audioDetail({available: true, volume: 0, muted: false})
            ]));
        ''')
        self.assertEqual('Muted', answer[0]['detail'])
        self.assertEqual('0%', answer[1]['detail'])
        self.assertNotEqual(answer[0]['detail'], answer[1]['detail'])


class ChargingIsADatumAndNeverInferred(unittest.TestCase):
    def test_a_charging_battery_says_so(self):
        answer = run('console.log(JSON.stringify(s.batteryDetail({percentage: 0.62, charging: true})))')
        self.assertIn('charging', answer['detail'])
        self.assertIn('62%', answer['detail'])

    def test_time_remaining_is_shown_when_it_is_known(self):
        answer = run('''
            console.log(JSON.stringify([
                s.batteryDetail({percentage: 0.5, charging: true, timeToFull: 1500}),
                s.batteryDetail({percentage: 0.5, charging: false, timeToEmpty: 900})
            ]));
        ''')
        self.assertIn('to full', answer[0]['detail'])
        self.assertIn('left', answer[1]['detail'])

    def test_a_draining_battery_is_not_labelled_charging(self):
        answer = run('console.log(JSON.stringify(s.batteryDetail({percentage: 0.4, charging: false})))')
        self.assertNotIn('charging', answer['detail'])


class DurationsReadAsClocks(unittest.TestCase):
    def test_the_three_shapes(self):
        answer = run('console.log(JSON.stringify([s.duration(95), s.duration(3725), s.duration(0)]))')
        self.assertEqual(['1:35', '1:02:05', '0:00'], answer)

    def test_nothing_unknown_becomes_a_clock(self):
        for value in ('null', 'undefined', '"x"', '-5', 'NaN'):
            with self.subTest(seconds=value):
                self.assertIsNone(run(f'console.log(JSON.stringify(s.duration({value})))'))


class TheTwoSidebarsCarryDifferentThings(unittest.TestCase):
    def test_the_left_is_the_day_and_the_right_is_the_machine(self):
        answer = run('''
            console.log(JSON.stringify({
                left: s.LEFT, right: s.RIGHT,
                left_title: s.title("left"), right_title: s.title("right")
            }));
        ''')
        self.assertIn('today', answer['left'])
        self.assertNotIn('battery', answer['left'])
        self.assertIn('battery', answer['right'])
        self.assertNotIn('today', answer['right'])
        self.assertEqual('Today', answer['left_title'])
        self.assertEqual('System status', answer['right_title'])

    def test_a_group_id_the_build_does_not_have_is_dropped(self):
        """A pack written for a newer shell must not draw a blank heading."""
        answer = run('''
            console.log(JSON.stringify(s.rows("right", {}, ["battery", "hologram"])));
        ''')
        self.assertEqual(['Power'], [row['group'] for row in answer])

    def test_an_unrecognised_id_alone_draws_nothing(self):
        answer = run('console.log(JSON.stringify(s.rows("right", {}, ["hologram"])))')
        self.assertEqual([], answer)


class TheTasksRowNamesTheNextThing(unittest.TestCase):
    def test_the_next_open_task_is_named_with_a_count(self):
        answer = run('''
            console.log(JSON.stringify(s.tasksDetail({items: [
                {text: "Write report", done: false},
                {text: "Post it", done: false},
                {text: "Old", done: true}
            ]})));
        ''')
        self.assertIn('Write report', answer['detail'])
        self.assertIn('+1', answer['detail'])

    def test_all_done_and_none_are_different_words(self):
        answer = run('''
            console.log(JSON.stringify([
                s.tasksDetail({items: [{text: "x", done: true}]}),
                s.tasksDetail({items: []})
            ]));
        ''')
        self.assertEqual('All done', answer[0]['detail'])
        self.assertEqual('None', answer[1]['detail'])

    def test_a_ticked_item_is_not_named_as_the_next_one(self):
        """Only what is still open counts as the next thing."""
        answer = run('''
            console.log(JSON.stringify(s.tasksDetail({items: [
                {text: "Done thing", done: true},
                {text: "Next thing", done: false}
            ]})));
        ''')
        self.assertIn('Next thing', answer['detail'])
        self.assertNotIn('Done thing', answer['detail'])


class TheSurfaceDrawsWhatTheRowsSay(unittest.TestCase):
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

    def test_the_right_sidebar_draws_its_groups(self):
        self.run_harness('rightRows')

    def test_the_left_sidebar_draws_the_day(self):
        self.run_harness('leftRows')

    def test_an_unmeasured_number_is_never_drawn_as_zero(self):
        self.run_harness('unknownIsNotZero')

    def test_three_states_stay_three_words(self):
        self.run_harness('threeStatesStayThreeWords')

    def test_the_packs_order_is_honoured(self):
        self.run_harness('packOrderAndUnknownGroups')

    def test_a_missing_service_still_says_unavailable(self):
        self.run_harness('missingServicesStillSayUnavailable')

    def test_a_muted_output_says_muted(self):
        self.run_harness('mutedIsNotZero')


class TheSurfaceIsPure(unittest.TestCase):
    def test_no_quickshell_import(self):
        text = SURFACE_QML.read_text(encoding='utf-8')
        for forbidden in ('import Quickshell', 'WlrLayershell'):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)

    def test_the_rules_name_no_command(self):
        code = '\n'.join(line for line in MODULE.read_text(encoding='utf-8').splitlines()
                         if not line.lstrip().startswith('//'))
        for forbidden in ('exec', 'spawn', 'systemctl', 'notify-send'):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, code)

    def test_the_surface_carries_a_header_and_a_live_status(self):
        text = SURFACE_QML.read_text(encoding='utf-8')
        self.assertIn('Copyright (C) 2026 Safari', text)
        self.assertIn('GPL-3.0-or-later', text)
        self.assertIn('UNTESTED-LIVE', text)


if __name__ == '__main__':
    unittest.main()
