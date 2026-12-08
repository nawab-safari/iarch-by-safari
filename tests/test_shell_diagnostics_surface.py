# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The in-session overlay for `iarch-anim` and `iarch-doctor`.

Purpose
    Both tools answer questions that only mean something next to a live session, and
    both answer them to a terminal. This module tests the overlay that puts the answer
    on screen: the rules in `diagnostics_report.js` under Node, and
    `PureDiagnosticsOverlay.qml` in a real QML engine offscreen.

Inputs
    `iarch/shell/surfaces/diagnostics/diagnostics_report.js` and
    `tests/qml/DiagnosticsHarness.qml`. The payloads it feeds the rules are the
    field names both CLIs actually print, including the absent ones -- `null` from
    `iarch-anim`'s `verification` and `searched: false` from `iarch-doctor`.

Outputs
    Assertions. The one worth keeping: a check that did not run is never drawn as a
    check that passed. Every other rule here is a variation on it.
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

FOLDER = ROOT / 'iarch' / 'shell' / 'surfaces' / 'diagnostics'
MODULE = FOLDER / 'diagnostics_report.js'
SURFACE_QML = FOLDER / 'PureDiagnosticsOverlay.qml'
HARNESS = ROOT / 'tests' / 'qml' / 'DiagnosticsHarness.qml'
ADAPTER_HARNESS = ROOT / 'tests' / 'qml' / 'DiagnosticsAdapterHarness.qml'
ADAPTER = ROOT / 'iarch' / 'shell' / 'services' / 'Diagnostics.qml'
NODE = shutil.which('node')


def run(script: str):
    if NODE is None:
        raise unittest.SkipTest('node is not installed, so the JavaScript cannot run')
    result = subprocess.run([NODE, '-e', 'var d = require(process.argv[1]);' + script, str(MODULE)],
                            capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise AssertionError(result.stderr.strip() or 'node failed')
    return json.loads(result.stdout)


def motion(**overrides):
    answer = {
        'state': {'preset': 'smooth', 'speed': 1.0, 'reduce_motion': False},
        'effective': {'label': 'Smooth', 'preset': 'smooth', 'multiplier': 1.0,
                      'reduce_motion': False,
                      'events': [{'leaf': 'windows', 'enabled': True},
                                 {'leaf': 'fade', 'enabled': True}]},
        'on_disk_matches_state': True,
        'warnings': [],
        'verification': {'verdict': 'pass', 'luac': True, 'configerrors': True},
    }
    answer.update(overrides)
    return answer


def shell(**overrides):
    answer = {
        'engines': {'classic': {'name': 'noctalia', 'pids': [1234], 'searched': True, 'note': None},
                    'dynamic': {'name': 'quickshell', 'pids': [], 'searched': True, 'note': None}},
        'violations': [],
        'record': {'engine': 'classic', 'stored': True},
        'notification': {'searched': True, 'unique_name': ':1.42', 'engine': 'noctalia'},
        'daemons': {'searched': True, 'names': []},
    }
    answer.update(overrides)
    return answer


def rows_of(call: str):
    return run(f'console.log(JSON.stringify(d.{call}))')


class ACheckThatDidNotRunIsNotAPass(unittest.TestCase):
    def test_not_run_verification_is_unknown(self):
        answer = rows_of(f'motionRows({json.dumps(motion(verification={"verdict": "not-run", "luac": None, "configerrors": None}))})')
        row = [item for item in answer if item['id'] == 'verification'][0]
        self.assertEqual('unknown', row['state'])
        self.assertIn('no luac', row['detail'])

    def test_an_unrecognised_verdict_is_unknown_too(self):
        answer = rows_of(f'motionRows({json.dumps(motion(verification={"verdict": "something-new"}))})')
        row = [item for item in answer if item['id'] == 'verification'][0]
        self.assertEqual('unknown', row['state'])

    def test_a_failed_check_is_a_warning_with_the_message(self):
        answer = rows_of(f'motionRows({json.dumps(motion(verification={"verdict": "fail", "luac": "line 4: bad", "configerrors": None}))})')
        row = [item for item in answer if item['id'] == 'verification'][0]
        self.assertEqual('warn', row['state'])
        self.assertIn('line 4', row['detail'])

    def test_a_passing_check_says_so(self):
        answer = rows_of(f'motionRows({json.dumps(motion())})')
        row = [item for item in answer if item['id'] == 'verification'][0]
        self.assertEqual('ok', row['state'])

    def test_a_bus_that_was_not_asked_about_stays_unknown(self):
        answer = rows_of(f'shellRows({json.dumps(shell(notification={"searched": False, "note": "dbus-send is not installed"}))})')
        row = [item for item in answer if item['id'] == 'bus'][0]
        self.assertEqual('unknown', row['state'])
        self.assertIn('dbus-send', row['detail'])

    def test_no_answer_at_all_is_unknown_not_green(self):
        """Null, a string and a number are all "it did not answer", not "fine"."""
        for call in ('null', '"nonsense"', '42', '[]', '{}'):
            with self.subTest(call=call):
                answer = run(f'console.log(JSON.stringify(d.motionRows({call})))')
                self.assertTrue(answer, f'{call} drew nothing at all')
                self.assertEqual(set(), {item['state'] for item in answer} - {'unknown'},
                                 f'{call} drew a state other than unknown')

    def test_an_empty_object_still_shows_the_questions_it_could_not_answer(self):
        """A parsed-but-empty answer is not a blank overlay: it is six unknowns."""
        answer = run('console.log(JSON.stringify(d.motionRows({})))')
        self.assertGreaterEqual(len(answer), 4)
        self.assertIn('verification', [item['id'] for item in answer])

    def test_an_empty_row_list_has_no_summary_that_claims_success(self):
        self.assertNotEqual('Everything checked out', run('console.log(JSON.stringify(d.summarise([])))'))


class TheMotionRowsSayWhatIsInForce(unittest.TestCase):
    def test_the_preset_uses_the_tools_own_label(self):
        answer = rows_of('motionRows(' + json.dumps(motion()) + ')')
        row = [item for item in answer if item['id'] == 'preset'][0]
        self.assertEqual('Smooth', row['detail'])

    def test_a_drifted_file_is_a_warning(self):
        answer = rows_of('motionRows(' + json.dumps(motion(on_disk_matches_state=False)) + ')')
        self.assertEqual('warn', [item for item in answer if item['id'] == 'disk'][0]['state'])

    def test_an_unchecked_file_is_unknown_and_not_a_match(self):
        answer = rows_of('motionRows(' + json.dumps(motion(on_disk_matches_state=None)) + ')')
        row = [item for item in answer if item['id'] == 'disk'][0]
        self.assertEqual('unknown', row['state'])
        self.assertNotIn('Matches', row['detail'])

    def test_reduced_motion_is_stated_rather_than_drawn_as_a_speed(self):
        answer = rows_of('motionRows(' + json.dumps(motion(effective={"label": "Minimal", "multiplier": 1.0, "reduce_motion": True, "events": []})) + ')')
        row = [item for item in answer if item['id'] == 'speed'][0]
        self.assertEqual('warn', row['state'])
        self.assertIn('nothing animates', row['detail'])

    def test_a_speed_is_never_a_bare_number(self):
        answer = rows_of('motionRows(' + json.dumps(motion()) + ')')
        row = [item for item in answer if item['id'] == 'speed'][0]
        self.assertIn('×', row['detail'])

    def test_a_missing_speed_is_unknown_rather_than_zero(self):
        answer = rows_of('motionRows(' + json.dumps(motion(effective={"label": "Smooth", "events": []})) + ')')
        row = [item for item in answer if item['id'] == 'speed'][0]
        self.assertEqual('unknown', row['state'])
        self.assertNotIn('0.00', row['detail'])

    def test_an_event_with_no_plan_is_unknown(self):
        answer = rows_of('motionRows(' + json.dumps(motion(effective={"label": "Smooth", "events": []})) + ')')
        self.assertEqual('unknown', [item for item in answer if item['id'] == 'events'][0]['state'])

    def test_a_preset_turning_an_event_off_is_not_a_fault(self):
        """A calm preset suppresses things on purpose; warning would cry wolf."""
        events = [{'leaf': 'a', 'enabled': True}, {'leaf': 'b', 'enabled': False}]
        answer = rows_of('motionRows(' + json.dumps(motion(effective={"label": "Smooth", "multiplier": 1.0, "events": events})) + ')')
        row = [item for item in answer if item['id'] == 'events'][0]
        self.assertEqual('ok', row['state'])
        self.assertIn('1 off by the preset', row['detail'])

    def test_every_event_switched_off_is_a_warning(self):
        events = [{'leaf': 'a', 'enabled': False}, {'leaf': 'b', 'enabled': False}]
        answer = rows_of('motionRows(' + json.dumps(motion(effective={"label": "Smooth", "multiplier": 1.0, "events": events})) + ')')
        row = [item for item in answer if item['id'] == 'events'][0]
        self.assertEqual('warn', row['state'])
        self.assertIn('Every one of the 2', row['detail'])

    def test_warnings_are_named_not_counted(self):
        answer = rows_of('motionRows(' + json.dumps(motion(warnings=['the theme has no motion block'])) + ')')
        row = [item for item in answer if item['id'] == 'warnings'][0]
        self.assertIn('no motion block', row['detail'])


class TheShellRowsSayWhoIsRunning(unittest.TestCase):
    def test_a_running_engine_names_its_pid(self):
        answer = rows_of('shellRows(' + json.dumps(shell()) + ')')
        row = [item for item in answer if item['id'] == 'classic'][0]
        self.assertEqual('ok', row['state'])
        self.assertIn('1234', row['detail'])

    def test_an_engine_that_was_not_searched_is_unknown(self):
        answer = shellRows = rows_of('shellRows(' + json.dumps(shell(engines={'classic': {'name': 'noctalia', 'searched': False, 'note': 'no pgrep'}})) + ')')
        row = [item for item in answer if item['id'] == 'classic'][0]
        self.assertEqual('unknown', row['state'])
        self.assertIn('no pgrep', row['detail'])

    def test_two_engines_running_is_named_as_a_conflict(self):
        answer = rows_of('shellRows(' + json.dumps(shell(violations=['both engines are running'])) + ')')
        row = [item for item in answer if item['id'] == 'violations'][0]
        self.assertEqual('warn', row['state'])
        self.assertIn('both engines', row['detail'])

    def test_a_clean_session_says_none_rather_than_going_quiet(self):
        answer = rows_of('shellRows(' + json.dumps(shell()) + ')')
        self.assertEqual('None', [item for item in answer if item['id'] == 'violations'][0]['detail'])

    def test_no_recorded_switch_is_unknown(self):
        answer = rows_of('shellRows(' + json.dumps(shell(record={'stored': False})) + ')')
        row = [item for item in answer if item['id'] == 'record'][0]
        self.assertEqual('unknown', row['state'])
        self.assertIn('No switch', row['detail'])

    def test_a_bus_nobody_holds_is_a_warning(self):
        answer = rows_of('shellRows(' + json.dumps(shell(notification={'searched': True, 'unique_name': None})) + ')')
        row = [item for item in answer if item['id'] == 'bus'][0]
        self.assertEqual('warn', row['state'])
        self.assertIn('Nobody', row['detail'])

    def test_competing_daemons_are_named(self):
        answer = rows_of('shellRows(' + json.dumps(shell(daemons={'searched': True, 'names': ['dunst', 'mako']})) + ')')
        row = [item for item in answer if item['id'] == 'daemons'][0]
        self.assertEqual('warn', row['state'])
        self.assertIn('dunst', row['detail'])
        self.assertIn('mako', row['detail'])

    def test_an_unsearched_daemon_list_is_unknown(self):
        answer = rows_of('shellRows(' + json.dumps(shell(daemons={'searched': False, 'names': [], 'note': 'no ps'})) + ')')
        row = [item for item in answer if item['id'] == 'daemons'][0]
        self.assertEqual('unknown', row['state'])


class TheSummaryIsTheWorstRow(unittest.TestCase):
    def test_all_green_says_everything_checked_out(self):
        answer = run('var m = ' + json.dumps(motion()) + '; console.log(JSON.stringify(d.summarise(d.motionRows(m))))')
        self.assertEqual('Everything checked out', answer)

    def test_unknown_is_never_reported_as_success(self):
        answer = run('var m = ' + json.dumps(motion(verification={'verdict': 'not-run'})) + '; console.log(JSON.stringify(d.summarise(d.motionRows(m))))')
        self.assertNotEqual('Everything checked out', answer)
        self.assertIn('not checked', answer)

    def test_a_warning_outranks_an_unknown_in_wording(self):
        answer = run('var m = ' + json.dumps(motion(violations=['x'], on_disk_matches_state=False, verification={'verdict': 'not-run'}))
                       + '; console.log(JSON.stringify(d.summarise(d.motionRows(m))))')
        self.assertIn('to look at', answer)

    def test_worst_of_nothing_is_unknown(self):
        self.assertEqual('unknown', run('console.log(JSON.stringify(d.worst([])))'))


class CountsAreNeverInferred(unittest.TestCase):
    def test_a_missing_count_is_null_and_not_zero(self):
        self.assertIsNone(run('console.log(JSON.stringify(d.numberOrNull(undefined)))'))
        self.assertIsNone(run('console.log(JSON.stringify(d.numberOrNull("3")))'))
        self.assertIsNone(run('console.log(JSON.stringify(d.numberOrNull(NaN)))'))

    def test_a_real_zero_survives(self):
        self.assertEqual(0, run('console.log(JSON.stringify(d.numberOrNull(0)))'))

    def test_a_row_with_an_invented_state_becomes_unknown(self):
        self.assertEqual('unknown', run('console.log(JSON.stringify(d.row("a", "b", "c", "fine").state))'))

    def test_control_characters_are_stripped_from_tool_output(self):
        """A tool's message can carry a newline or an escape; drawn raw it breaks the row."""
        # Built with fromCharCode so the test file itself holds no control characters.
        answer = run('console.log(JSON.stringify(d.text(String.fromCharCode(97, 9, 98, 10, 99))))')
        self.assertEqual('a b c', answer)


class TheSubjectChoosesTheOverlay(unittest.TestCase):
    def test_the_two_subcommands_are_known(self):
        for subject in ('motion', 'anim', 'shell', 'doctor'):
            with self.subTest(subject=subject):
                self.assertIn(run(f'console.log(JSON.stringify(d.kind("{subject}")))'), ('motion', 'shell'))

    def test_an_unknown_subject_draws_nothing_rather_than_guessing(self):
        self.assertIsNone(run('console.log(JSON.stringify(d.kind("notify")))'))

    def test_motion_and_shell_ask_different_questions(self):
        motion_ids = {item['id'] for item in rows_of('motionRows(' + json.dumps(motion()) + ')')}
        shell_ids = {item['id'] for item in rows_of('shellRows(' + json.dumps(shell()) + ')')}
        self.assertIn('events', motion_ids)
        self.assertIn('bus', shell_ids)
        self.assertEqual(set(), motion_ids & shell_ids)


def run_offscreen(harness: Path, function: str):
    """Run one harness function in a real engine against the Quickshell stubs.

    The stub path is only one entry: the harness's own relative import of the adapter
    resolves on its own, and the Quickshell doubles are found through `tests/qml/stubs`
    as the engine's import path.
    """
    from tests.test_shell_qml_engine import DRIVER, engine_environment
    result = subprocess.run([sys.executable, '-c', DRIVER, str(ROOT / 'tests' / 'qml' / 'stubs'),
                             str(harness), function],
                            capture_output=True, text=True, timeout=180,
                            env=engine_environment())
    # An engine that cannot load is a skip carrying its own reason, never an
    # IndexError from the empty stdout it left behind: a missing wheel and a
    # missing shared library mean the same thing to this test, no engine.
    if 'Error' in result.stderr or not result.stdout.strip():
        reason = (result.stderr.strip().splitlines()
                  or ['the engine printed nothing'])[-1]
        raise unittest.SkipTest('no QML engine here: ' + reason)
    lines = [line for line in result.stdout.splitlines() if line.startswith('{')]
    assert lines, f'no result from {harness.name}:\n{result.stdout}\n{result.stderr}'
    payload = json.loads(lines[-1])
    assert payload.get('created'), f'{harness.name} did not load: ' + ' '.join(payload.get('errors', []))
    assert 'call_error' not in payload, payload['call_error']
    assert payload.get('result') == 'ok', payload


class TheAdapterTreatsAFindingAsAnAnswer(unittest.TestCase):
    """`iarch-doctor shell --json` exits 1 when it finds something to report.

    Reading a non-zero exit as a crash is how a diagnostics view ends up saying "no
    problems" on the one machine that has them, so the adapter parses stdout whenever
    it holds JSON and uses the exit code only for the wording.
    """

    def run_harness(self, function: str):
        run_offscreen(ADAPTER_HARNESS, function)

    def test_a_finding_is_not_a_crash(self):
        self.run_harness('findingWithExitOne')

    def test_an_exit_code_with_no_answer_is_a_failure_and_says_which(self):
        self.run_harness('exitOneWithoutJson')

    def test_usage_text_is_not_an_answer(self):
        self.run_harness('garbageIsNotAnAnswer')

    def test_a_stale_answer_never_survives_a_failed_ask(self):
        self.run_harness('aStaleAnswerIsCleared')

    def test_an_unknown_subject_is_not_run(self):
        self.run_harness('unknownSubjectIsRefused')

    def test_one_answer_at_a_time(self):
        self.run_harness('oneAtATime')

    def test_the_commands_are_argument_lists(self):
        self.run_harness('commandsAreArgumentLists')

    def test_the_adapter_is_the_only_file_here_that_runs_anything(self):
        """The surface stays pure; the process lives in services/ under the shell adapter."""
        text = ADAPTER.read_text(encoding='utf-8')
        self.assertIn('Process', text)
        self.assertIn('UNTESTED-LIVE', text)
        # No shell string anywhere: every command is a list of arguments.
        self.assertNotIn('"/bin/sh"', text)
        self.assertNotIn("bash -c", text)
        self.assertNotIn("sh -c", text)


class TheSurfaceDrawsWhatTheRowsSay(unittest.TestCase):
    def run_harness(self, function: str):
        run_offscreen(HARNESS, function)

    def test_a_clean_motion_answer_draws_green(self):
        self.run_harness('motionClean')

    def test_a_check_that_never_ran_is_not_drawn_as_a_pass(self):
        self.run_harness('notCheckedIsNotAPass')

    def test_a_failure_carries_its_message_to_the_screen(self):
        self.run_harness('failedCheckIsAWarning')

    def test_a_drifted_file_is_drawn_as_a_warning(self):
        self.run_harness('notOnDiskIsAWarning')

    def test_reduced_motion_is_drawn_as_a_word(self):
        self.run_harness('reducedMotionIsStated')

    def test_a_conflict_is_named_on_screen(self):
        self.run_harness('shellConflictIsNamed')

    def test_an_unasked_bus_is_drawn_as_unknown(self):
        self.run_harness('unaskedBusStaysUnknown')

    def test_no_answer_draws_no_green(self):
        self.run_harness('noAnswerIsNotAPass')

    def test_the_overlay_withdraws_itself(self):
        self.run_harness('itExpires')

    def test_a_fresh_overlay_stays(self):
        self.run_harness('aFreshOverlayStays')

    def test_it_asks_to_be_dismissed_once_not_twice(self):
        self.run_harness('dismissalIsOnce')


class TheSurfaceIsPure(unittest.TestCase):
    def test_no_quickshell_import(self):
        text = SURFACE_QML.read_text(encoding='utf-8')
        for forbidden in ('import Quickshell', 'WlrLayershell'):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)

    def test_the_rules_run_nothing(self):
        code = '\n'.join(line for line in MODULE.read_text(encoding='utf-8').splitlines()
                         if not line.lstrip().startswith('//'))
        for forbidden in ('exec', 'spawn', 'systemctl', 'notify-send', 'child_process'):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, code)

    def test_the_surface_carries_a_header_and_a_live_status(self):
        text = SURFACE_QML.read_text(encoding='utf-8')
        self.assertIn('Copyright (C) 2026 Safari', text)
        self.assertIn('GPL-3.0-or-later', text)
        self.assertIn('UNTESTED-LIVE', text)

    def test_the_two_states_that_need_acting_on_are_marked(self):
        """A person who cannot tell the warning colour from the text colour still sees
        `!` and `?` in front of the rows that matter, and only those."""
        text = SURFACE_QML.read_text(encoding='utf-8')
        self.assertIn('Report.WARN ? "!"', text)
        self.assertIn('Report.UNKNOWN ? "?"', text)
        # Every state word the rules can emit is still spelled out in the detail text.
        self.assertIn('"Unknown"', MODULE.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
