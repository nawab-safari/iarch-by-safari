# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The session menu, and the rule that made it a menu.

Purpose
    Part 3 asks for a power menu — lock, logout, suspend, reboot, shutdown — with a
    confirmation in front of the destructive ones, wired through shell IPC. The
    repository already had most of it bound, and its own checker
    (`iarch/cli/iarch_keybinds.py`) refuses to put a session-ending action on a key
    at all: "bind the menu instead". So this module asserts two things — that the
    menu's confirmation cannot be skipped, and that the key map still obeys the rule
    the menu exists to satisfy.

Inputs
    `iarch/shell/surfaces/power/`, `data/keybinds.default.json` and the profile
    records the shell IPC verbs come from.

Outputs
    Assertions. The sharp one is over the whole closed set of actions: `begin()` may
    never return a runnable destructive action, so one press is never enough.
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
from iarch.cli import iarch_keybinds  # noqa: E402

POWER = ROOT / 'iarch/shell/surfaces/power'
ACTIONS = POWER / 'power_actions.js'
HARNESS = 'PowerHarness.qml'
KEYBINDS = ROOT / 'data/keybinds.default.json'


def node() -> str:
    found = shutil.which('node')
    if found is None:
        raise unittest.SkipTest('node is not installed')
    return found


def call(expression: str):
    script = (f'const a = require({json.dumps(str(ACTIONS))});'
              'Object.assign(globalThis, a);'
              f'console.log(JSON.stringify({expression}));')
    result = subprocess.run([node(), '-e', script], capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


class NoDestructiveActionIsOnePress(unittest.TestCase):
    def test_the_menu_offers_exactly_the_five_part_three_names(self):
        self.assertEqual(['lock', 'suspend', 'logout', 'reboot', 'shutdown'],
                         [action['id'] for action in call('ACTIONS')])

    def test_lock_and_suspend_are_the_two_that_are_not_destructive(self):
        """They are undoable -- log back in, or wake the machine."""
        destructive = {action['id'] for action in call('ACTIONS') if action['destructive']}
        self.assertEqual({'logout', 'reboot', 'shutdown'}, destructive)

    def test_begin_never_returns_a_runnable_destructive_action(self):
        """The invariant, over the whole closed set rather than the three names."""
        for action in call('ACTIONS'):
            with self.subTest(id=action['id']):
                result = call(f'begin(idle(), "{action["id"]}", 1000)')
                if action['destructive']:
                    self.assertNotIn('run', result, 'one press was enough')
                    self.assertEqual(action['id'], result['armed'])
                    self.assertTrue(result['confirmation'])
                else:
                    self.assertEqual(action['id'], result['run'])

    def test_confirming_requires_the_armed_id_and_the_clock(self):
        state = call('begin(idle(), "reboot", 1000)')
        script = (f'const a = require({json.dumps(str(ACTIONS))});'
                  f'const s = {json.dumps(json.dumps(state))};'
                  'console.log(JSON.stringify({'
                  ' right: a.confirm(a.begin(a.idle(), "reboot", 1000), "reboot", 2000),'
                  ' wrong: a.confirm(a.begin(a.idle(), "reboot", 1000), "shutdown", 2000),'
                  ' late: a.confirm(a.begin(a.idle(), "reboot", 1000), "reboot", 1000 + a.ARM_WINDOW_MS + 1),'
                  ' fresh: a.confirm(a.idle(), "reboot", 2000) }));')
        payload = json.loads(subprocess.run([node(), '-e', script], capture_output=True,
                                            text=True, timeout=60).stdout)
        self.assertEqual('reboot', payload['right'].get('run'))
        self.assertIn('refused', payload['wrong'])
        self.assertIn('refused', payload['late'])
        self.assertIn('refused', payload['fresh'])

    def test_an_answer_before_the_question_is_refused(self):
        """The window has two ends, and only the upper one used to be checked.

        `now - armedAt > ARM_WINDOW_MS` is false for a clock that went backwards, so a
        stalled or re-read clock answering before the question was asked counted as an
        answer inside the window -- and `confirm` ran the destructive action with no
        window at all. This is the one state machine in the shell where that powers the
        machine off, so both ends and a non-finite clock are checked.
        """
        script = (f'const a = require({json.dumps(str(ACTIONS))});'
                  'const armed = {armed: "shutdown", armedAt: 10000, confirmation: "x"};'
                  'console.log(JSON.stringify({'
                  ' backwards: a.confirm(armed, "shutdown", 1000),'
                  ' at_start: a.confirm(armed, "shutdown", 10000),'
                  ' inside: a.confirm(armed, "shutdown", 12000),'
                  ' at_end: a.confirm(armed, "shutdown", 10000 + a.ARM_WINDOW_MS),'
                  ' past_end: a.confirm(armed, "shutdown", 10000 + a.ARM_WINDOW_MS + 1),'
                  ' nan_arm: a.begin(a.idle(), "shutdown", NaN),'
                  ' nan_confirm: a.confirm(armed, "shutdown", NaN),'
                  ' no_start: a.confirm({armed: "shutdown", confirmation: "x"}, "shutdown", 1000)'
                  ' }));')
        payload = json.loads(subprocess.run([node(), '-e', script], capture_output=True,
                                            text=True, timeout=60).stdout)
        for name in ('backwards', 'past_end', 'nan_arm', 'nan_confirm', 'no_start'):
            with self.subTest(case=name):
                self.assertIn('refused', payload[name], name)
                self.assertNotIn('run', payload[name], name)
        for name in ('at_start', 'inside', 'at_end'):
            with self.subTest(case=name):
                self.assertEqual('shutdown', payload[name].get('run'), name)

    def test_the_question_names_the_action_rather_than_saying_are_you_sure(self):
        for identifier, word in (('logout', 'Log out'), ('reboot', 'Restart'),
                                 ('shutdown', 'Shut down')):
            with self.subTest(id=identifier):
                question = call(f'question("{identifier}")')
                self.assertIn(word, question)
        self.assertEqual('', call('question("lock")'))

    def test_an_unknown_action_is_refused_in_words(self):
        self.assertIn('refused', call('begin(idle(), "coffee", 1000)'))
        self.assertEqual('', call('label("coffee")'))


class TheKeyMapStillObeysTheRuleTheMenuExistsFor(unittest.TestCase):
    """The menu is the confirmation; a key that ends a session would be the bug."""

    def test_no_binding_ends_a_session_or_the_machine(self):
        data = json.loads(KEYBINDS.read_text(encoding='utf-8'))
        for binding in data['bindings']:
            if not binding.get('enabled', True):
                continue
            with self.subTest(id=binding['id']):
                self.assertIsNone(iarch_keybinds.destructive_reason(binding['action']))

    def test_the_menu_itself_is_reachable_from_a_key_through_shell_ipc(self):
        """Part 3 names Super+Shift+E; the map calls it session.exit-menu."""
        data = json.loads(KEYBINDS.read_text(encoding='utf-8'))
        menus = [b for b in data['bindings']
                 if (b.get('action') or {}).get('verb') == 'panel-toggle'
                 and (b.get('action') or {}).get('args') == ['session']]
        self.assertTrue(menus, 'nothing opens the session panel')
        keys = {'+'.join(b['mods']) + '+' + b['key'] for b in menus}
        self.assertIn('SUPER+SHIFT+E', keys)

    def test_lock_is_bound_and_is_not_destructive(self):
        data = json.loads(KEYBINDS.read_text(encoding='utf-8'))
        lock = [b for b in data['bindings'] if b['id'] == 'applications.lock-screen']
        self.assertEqual(1, len(lock))
        self.assertEqual(['noctalia', 'msg', 'session', 'lock'], lock[0]['action']['command'])
        self.assertIsNone(iarch_keybinds.destructive_reason(lock[0]['action']))

    def test_every_session_action_the_menu_offers_exists_in_the_ipc_record(self):
        """A menu row that sends an action the shell has no verb for is a dead row."""
        record = json.loads((ROOT / 'data/design/noctalia-ipc.json').read_text(encoding='utf-8'))
        session = [v for v in record['verbs'] if v['verb'] == 'session']
        self.assertEqual(1, len(session))
        choices = session[0]['arguments'][0]['choices']
        for action in call('ACTIONS'):
            with self.subTest(id=action['id']):
                self.assertIn(action['id'], choices)


class TheMenuIsPure(unittest.TestCase):
    def test_no_shell_import_no_colour_no_oversize_file(self):
        for path in sorted(POWER.iterdir()):
            if path.suffix not in ('.qml', '.js'):
                continue
            with self.subTest(path=path.name):
                text = path.read_text(encoding='utf-8')
                self.assertNotIn('import Quickshell', text)
                self.assertNotRegex(text, r'"#[0-9a-fA-F]{3,8}"')
                self.assertLess(len(text.splitlines()), 400)
                self.assertIn('Copyright (C) 2026 Safari', text)

    def test_the_view_does_not_send_a_session_action_itself(self):
        text = (POWER / 'PurePowerMenu.qml').read_text(encoding='utf-8')
        self.assertNotIn('noctalia', text)
        self.assertNotIn('systemctl', text)
        self.assertNotIn('loginctl', text)


class TheMenuBuildsOffscreen(unittest.TestCase):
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

    def test_the_menu_builds_with_all_five_actions(self):
        self.assert_ok('builds')

    def test_a_safe_action_is_one_press(self):
        self.assert_ok('safeActionIsOnePress')

    def test_a_destructive_action_is_not(self):
        self.assert_ok('destructiveNeedsTwoPresses')

    def test_the_second_press_confirms_the_armed_action(self):
        self.assert_ok('armedPressConfirms')

    def test_pressing_something_else_is_a_new_choice_not_a_confirmation(self):
        self.assert_ok('otherActionIsNotAConfirmation')

    def test_the_question_names_the_action(self):
        self.assert_ok('theQuestionNamesTheAction')

    def test_an_expired_confirmation_is_refused(self):
        self.assert_ok('expiredConfirmationIsRefused')

    def test_refusals_are_spoken(self):
        self.assert_ok('refusalsAreSpoken')


if __name__ == '__main__':
    unittest.main()
