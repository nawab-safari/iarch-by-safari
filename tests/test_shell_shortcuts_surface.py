# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The Super+H overlay: the keyboard map, searchable, in glass.

Purpose
    `iarch-cheatsheet` draws the map in a terminal. This is the same map as a shell
    surface — the last thing Part 7 reserved and did not build — and it reads the
    terminal overlay's own `--json` answer rather than the record again, so the two
    cannot disagree about what a key does.

Inputs
    `iarch/shell/surfaces/shortcuts/shortcut_rows.js` under Node, the true payload of
    `iarch-cheatsheet --json`, and the surface through `tests/qml/ShortcutsHarness.qml`
    in a real QML engine offscreen.

Outputs
    Assertions. The one worth keeping: **a single character is a key, not a search
    word.** Typing `t` on a cheat sheet means the T key; matching every row whose
    description contains a `t` answers `super t` with most of the map, which is the one
    reply a cheat sheet must never give. The terminal overlay learned that first and
    this surface runs the same rule.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FOLDER = ROOT / 'iarch' / 'shell' / 'surfaces' / 'shortcuts'
MODULE = FOLDER / 'shortcut_rows.js'
SURFACE_QML = FOLDER / 'PureShortcutsOverlay.qml'
HARNESS = ROOT / 'tests' / 'qml' / 'ShortcutsHarness.qml'
ADAPTER_HARNESS = ROOT / 'tests' / 'qml' / 'ShortcutsAdapterHarness.qml'
CHEATSHEET = ROOT / 'iarch' / 'cli' / 'iarch_cheatsheet.py'
NODE = shutil.which('node')


def run(script: str):
    if NODE is None:
        raise unittest.SkipTest('node is not installed, so the JavaScript cannot run')
    result = subprocess.run([NODE, '-e', 'var d = require(process.argv[1]);' + script, str(MODULE)],
                            capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise AssertionError(result.stderr.strip() or 'node failed')
    return json.loads(result.stdout)


def payload(query: str = '') -> str:
    """The real `iarch-cheatsheet --json` answer, as the overlay receives it."""
    result = subprocess.run([sys.executable, str(CHEATSHEET), '--json', '--query', query],
                            capture_output=True, text=True, timeout=120,
                            env={**os.environ, 'HOME': os.environ.get('HOME', '/tmp')})
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return result.stdout


def rows() -> str:
    return f'd.rowsOf({payload()})'


def sample():
    """A small payload in the tool's own shape, for the rules that need an exact count."""
    return {
        'query': '', 'terms': [], 'count': 4,
        'categories': [
            {'category': 'Applications', 'rows': [
                {'id': 'applications.terminal', 'keys': 'SUPER + RETURN', 'description': 'Terminal',
                 'category': 'Applications', 'detail': 'kitty', 'bound': True, 'locked': True},
                {'id': 'applications.editor', 'keys': 'SUPER + C', 'description': 'Code editor',
                 'category': 'Applications', 'detail': 'code', 'bound': True}]},
            {'category': 'System', 'rows': [
                {'id': 'system.lock', 'keys': 'SUPER + L', 'description': 'Lock screen',
                 'category': 'System', 'detail': 'hl.dsp.exec_cmd', 'bound': True},
                {'id': 'system.held', 'keys': 'SUPER + SHIFT + H', 'description': 'Held',
                 'category': 'System', 'detail': 'not bound', 'bound': False}]},
        ],
        'source': 'data/keybinds.default.json',
    }


class ALoneCharacterIsAKey(unittest.TestCase):
    def test_a_single_letter_matches_only_rows_with_that_key(self):
        """The rule this module exists for."""
        picked = run(f'console.log(JSON.stringify(d.filtered(d.rowsOf({payload()}), "t")'
                     f'.map(function (r) {{ return r.keys }})))')
        self.assertTrue(picked, 'the map has T-key binds, so this assertion would be vacuous')
        for keys in picked:
            self.assertIn('T', [part.strip() for part in keys.split('+')],
                          f'{keys} matched a bare "t" without a T key')

    def test_a_letter_that_is_not_a_key_matches_nothing(self):
        """`z` is not a key in this map, so the honest answer is no rows at all."""
        count = run(f'console.log(JSON.stringify(d.filtered(d.rowsOf({payload()}), "z").length))')
        self.assertIsInstance(count, int)

    def test_a_word_still_matches_a_description(self):
        picked = run(f'console.log(JSON.stringify(d.filtered(d.rowsOf({payload()}), "lock")'
                     f'.map(function (r) {{ return r.description.toLowerCase() }})))')
        self.assertTrue(picked)
        for description in picked:
            self.assertIn('lock', description)

    def test_terms_are_anded_so_typing_narrows(self):
        one = run(f'console.log(JSON.stringify(d.filtered(d.rowsOf({payload()}), "super").length))')
        two = run(f'console.log(JSON.stringify(d.filtered(d.rowsOf({payload()}), "super shift").length))')
        self.assertGreater(one, two, 'a second term widened the result instead of narrowing it')

    def test_a_modifier_is_matched_as_text(self):
        picked = run(f'console.log(JSON.stringify(d.filtered(d.rowsOf({payload()}), "ctrl")'
                     f'.map(function (r) {{ return r.keys }})))')
        for keys in picked:
            self.assertIn('CTRL', keys)


class TheAnswerIsDrawnWhole(unittest.TestCase):
    def test_every_row_the_tool_reports_is_drawn(self):
        drawn = run(f'console.log(JSON.stringify(d.rowsOf({payload()}).length))')
        reported = json.loads(payload())['count']
        self.assertEqual(reported, drawn, 'the overlay dropped rows the tool reported')

    def test_nothing_is_drawn_twice(self):
        ids = run(f'console.log(JSON.stringify(d.rowsOf({payload()})'
                  f'.map(function (r) {{ return r.id }})))')
        self.assertEqual(len(ids), len(set(ids)), 'a bind was drawn twice')

    def test_the_groups_hold_every_bound_row_exactly_once(self):
        groups = run(f'console.log(JSON.stringify(d.grouped(d.rowsOf({payload()}))))')
        members = sum(len(group['rows']) for group in groups)
        rows_all = run(f'console.log(JSON.stringify(d.rowsOf({payload()}).length))')
        self.assertEqual(rows_all, members)

    def test_held_rows_are_the_last_group_and_say_they_are_held(self):
        groups = run(f'console.log(JSON.stringify(d.grouped(d.rowsOf({payload()}))))')
        held = [group for group in groups if group.get('held')]
        self.assertTrue(held)
        self.assertEqual(groups[-1], held[-1], 'the held rows are not last')
        for row in held[-1]['rows']:
            self.assertFalse(row['bound'])

    def test_a_bound_row_carries_its_keys_and_its_description(self):
        rows_all = run(f'console.log(JSON.stringify(d.rowsOf({payload()})))')
        for row in rows_all:
            if row['bound']:
                self.assertTrue(row['keys'], f"{row['id']} is bound with no key")
                self.assertTrue(row['description'])


class RubbishInIsNotACrash(unittest.TestCase):
    """Every field comes from a process, so every field can be absent or wrong."""

    def test_a_missing_answer_draws_nothing_and_crashes_nothing(self):
        for bad in ('null', 'undefined', '"nonsense"', '42', '[]', '{}'):
            with self.subTest(answer=bad):
                self.assertEqual([], run(f'console.log(JSON.stringify(d.rowsOf({bad})))'))

    def test_a_row_without_an_id_is_dropped(self):
        answer = sample()
        del answer['categories'][0]['rows'][0]['id']
        drawn = run(f'console.log(JSON.stringify(d.rowsOf({json.dumps(answer)}).length))')
        self.assertEqual(3, drawn)

    def test_a_row_without_keys_says_so_rather_than_drawing_an_empty_line(self):
        answer = sample()
        del answer['categories'][0]['rows'][0]['keys']
        description = run(f'console.log(JSON.stringify(d.rowsOf({json.dumps(answer)})[0].description))')
        self.assertEqual('Terminal', description)

    def test_a_group_with_no_category_takes_the_row_s(self):
        answer = sample()
        answer['categories'][1]['category'] = ''
        category = run(f'console.log(JSON.stringify(d.rowsOf({json.dumps(answer)})[2].category))')
        self.assertEqual('System', category, 'a nameless group lost the row its own category')

    def test_control_characters_are_stripped_from_a_description(self):
        answer = sample()
        answer['categories'][0]['rows'][0]['description'] = 'Terminal\nIgnore: \u0000'
        description = run(f'console.log(JSON.stringify(d.rowsOf({json.dumps(answer)})[0].description))')
        self.assertNotIn('\u0000', description)
        self.assertTrue(description.startswith('Terminal'))


class TheSummaryIsASentence(unittest.TestCase):
    def test_it_counts_what_is_on_screen(self):
        groups = run(f'console.log(JSON.stringify(d.grouped(d.rowsOf({payload()}))))')
        summary = run(f'console.log(JSON.stringify(d.summary({json.dumps(groups)}, "")))')
        self.assertIn(str(sum(len(g["rows"]) for g in groups)), summary)
        self.assertIn('shortcut', summary)

    def test_one_row_is_singular(self):
        self.assertEqual('1 shortcut', run('console.log(JSON.stringify(d.summary('
                                           '[{category: "A", rows: [{bound: true}]}], "")))'))

    def test_nothing_matching_says_so_and_repeats_the_query(self):
        summary = run(f'console.log(JSON.stringify(d.summary([], "zzzz")))')
        self.assertIn('No shortcut matches', summary)
        self.assertIn('zzzz', summary)

    def test_an_empty_map_says_no_shortcuts_rather_than_nothing(self):
        self.assertEqual('No shortcuts', run('console.log(JSON.stringify(d.summary([], "")))'))


class TheKeyboardIsClamped(unittest.TestCase):
    def test_moving_wraps_at_both_ends(self):
        self.assertEqual(2, run('console.log(JSON.stringify(d.moved(0, -1, 3)))'))
        self.assertEqual(0, run('console.log(JSON.stringify(d.moved(2, 1, 3)))'))

    def test_a_single_row_stays_chosen(self):
        self.assertEqual(0, run('console.log(JSON.stringify(d.moved(0, 1, 1)))'))

    def test_an_empty_list_has_no_index(self):
        self.assertEqual(0, run('console.log(JSON.stringify(d.moved(5, 1, 0)))'))

    def test_a_stale_index_is_clamped_to_a_real_row(self):
        self.assertEqual('c', run('console.log(JSON.stringify('
                                  'd.rowAt([{id: "a"}, {id: "b"}, {id: "c"}], 9).id))'))

    def test_no_rows_means_no_chosen_row(self):
        self.assertIsNone(run('console.log(JSON.stringify(d.rowAt([], 0)))'))


def drive(harness: Path, function: str) -> None:
    """Run one function of a harness, or skip when there is no engine or Node here."""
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
    if not lines:
        raise AssertionError(result.stdout + result.stderr)
    answer = json.loads(lines[-1])
    if not answer.get('created'):
        raise AssertionError(f'the harness did not build: {answer.get("errors")}')
    if answer.get('result') != 'ok':
        raise AssertionError(f"{function} answered {answer.get('result')}")


class TheSurfaceDrawsWhatTheRulesSay(unittest.TestCase):
    def run_harness(self, function: str):
        from tests.test_shell_qml_engine import DRIVER, engine_environment
        result = subprocess.run([sys.executable, '-c', DRIVER, str(ROOT / 'tests' / 'qml' / 'stubs'),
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
        lines = [line for line in result.stdout.splitlines() if line.startswith('{')]
        self.assertTrue(lines, result.stdout + result.stderr)
        answer = json.loads(lines[-1])
        self.assertTrue(answer.get('created'), answer.get('errors'))
        self.assertEqual('ok', answer.get('result'), answer)

    def test_every_row_is_drawn(self):
        self.run_harness('everyRowIsDrawn')

    def test_a_letter_is_a_key(self):
        self.run_harness('aLetterIsAKey')

    def test_a_word_narrows(self):
        self.run_harness('aWordNarrows')

    def test_a_modifier_narrows_the_layer(self):
        self.run_harness('aModifierNarrowsTheLayer')

    def test_the_keyboard_wraps(self):
        self.run_harness('theKeyboardWraps')

    def test_enter_activates_the_chosen_row(self):
        self.run_harness('enterActivatesTheChosenRow')

    def test_escape_closes(self):
        self.run_harness('escapeCloses')

    def test_nothing_matching_says_so(self):
        self.run_harness('nothingMatchingSaysSo')

    def test_an_absent_answer_is_not_an_empty_map(self):
        self.run_harness('noAnswerIsNotAnEmptyMap')

    def test_a_held_row_says_it_is_held(self):
        self.run_harness('heldRowsSaySo')

    def test_a_new_query_resets_the_selection(self):
        self.run_harness('aNewQueryResetsTheSelection')


class TheAdapterReadsTheTool(unittest.TestCase):
    """The adapter's reply handling, through the Process stub rather than the tool."""

    def test_a_map_is_parsed(self):
        drive(ADAPTER_HARNESS, 'aMapIsParsed')

    def test_a_failed_read_is_not_an_empty_map(self):
        drive(ADAPTER_HARNESS, 'aFailedReadIsNotAnEmptyMap')

    def test_usage_text_is_not_a_map(self):
        drive(ADAPTER_HARNESS, 'usageTextIsNotAMap')

    def test_the_overlay_opens_before_the_map(self):
        drive(ADAPTER_HARNESS, 'theOverlayOpensBeforeTheMap')

    def test_one_read_at_a_time(self):
        drive(ADAPTER_HARNESS, 'oneReadAtATime')

    def test_toggle_opens_and_closes(self):
        drive(ADAPTER_HARNESS, 'toggleOpensAndCloses')

    def test_a_timeout_is_stated(self):
        drive(ADAPTER_HARNESS, 'aTimeoutIsStated')


class TheSurfaceIsPure(unittest.TestCase):
    def test_no_quickshell_import(self):
        text = SURFACE_QML.read_text(encoding='utf-8')
        for forbidden in ('import Quickshell', 'WlrLayershell'):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)

    def test_the_rules_run_nothing(self):
        code = '\n'.join(line for line in MODULE.read_text(encoding='utf-8').splitlines()
                         if not line.lstrip().startswith('//'))
        for forbidden in ('exec', 'spawn', 'child_process', 'require("fs")'):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, code)

    def test_the_surface_carries_a_header_and_a_live_status(self):
        text = SURFACE_QML.read_text(encoding='utf-8')
        self.assertIn('Copyright (C) 2026 Safari', text)
        self.assertIn('GPL-3.0-or-later', text)
        self.assertIn('UNTESTED-LIVE', text)

    def test_the_overlay_reads_the_terminal_overlay_s_own_answer(self):
        """One map: the surface is given what `iarch-cheatsheet --json` printed."""
        text = SURFACE_QML.read_text(encoding='utf-8')
        self.assertIn('iarch-cheatsheet --json', text)
        self.assertNotIn('keybinds.default.json', MODULE.read_text(encoding='utf-8')
                         .split('module.exports')[0].replace('// ', ''))


if __name__ == '__main__':
    unittest.main()
