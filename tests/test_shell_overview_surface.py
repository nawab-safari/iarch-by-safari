# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The overview surface: grid math, window actions, and the fake-compositor order.

Purpose
    Part 3's overview is where a person closes the wrong window fastest, so its
    window actions are resolved by a pure module (`window_actions.js`) that a fake
    compositor can inspect, rather than by QML calling Hyprland from a click
    handler. This module asserts two things: the arithmetic of the tiles, and the
    exact sequence of calls a menu choice produces.

Inputs
    `iarch/shell/surfaces/overview/` and the existing `runtime/overview.js` and
    `runtime/workspace_state.js`. Node for the JavaScript, a PySide6 engine for the
    QML harness; each skips with its own reason.

Outputs
    Assertions. The one that matters most is the ordering one: on Hyprland v0.57.2
    there is no address-targeted close, so closing a window that is not focused is
    "focus, then close". A version that closes first acts on whatever the person
    last looked at.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests import test_shell_qml_engine as qml_engine  # noqa: E402

OVERVIEW = ROOT / 'iarch/shell/surfaces/overview'
ACTIONS = OVERVIEW / 'window_actions.js'
HARNESS = 'OverviewFakeHarness.qml'


def node() -> str:
    found = shutil.which('node')
    if found is None:
        raise unittest.SkipTest('node is not installed')
    return found


def call(expression: str):
    script = f'const a = require({json.dumps(str(ACTIONS))}); console.log(JSON.stringify(a.{expression}));'
    result = subprocess.run([node(), '-e', script], capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


class WindowActionsResolveToStepsNotStrings(unittest.TestCase):
    """The module produces steps; the adapter picks the dispatcher."""

    def test_the_four_menu_actions_are_the_ones_part_three_names(self):
        self.assertEqual(['close', 'focus', 'dump-to', 'swap-with'], call('ACTIONS'))

    def test_only_a_real_address_is_accepted(self):
        valid = ['0x1', '0x1a2b', '0x' + 'f' * 16]
        invalid = ['1a2b', '0X1A2B', '', None, '0x', '0x' + 'f' * 20, '0xZZ', 'address:0x1', 42]
        for value in valid:
            with self.subTest(value=value):
                self.assertEqual(value, call(f'addressOf({{address: {json.dumps(value)}}})'))
        for value in invalid:
            with self.subTest(value=value):
                self.assertIsNone(call(f'addressOf({{address: {json.dumps(value)}}})'))

    def test_closing_an_unfocused_window_focuses_it_first(self):
        """The whole reason this module exists: v0.57.2 has no targeted close."""
        result = call('resolve("close", {address: "0x1a2b"}, 1, {activeWindow: null, windows: []})')
        self.assertEqual(['focus', 'close'], result['steps'])

    def test_closing_the_focused_window_does_not_focus_it_again(self):
        result = call('resolve("close", {address: "0x1a2b"}, 1, {activeWindow: {address: "0x1a2b"}})')
        self.assertEqual(['close'], result['steps'])

    def test_an_unknown_action_and_a_bad_workspace_are_refused_with_a_reason(self):
        self.assertIn('reason', call('resolve("explode", {address: "0x1"}, 1, null)'))
        self.assertIn('reason', call('resolve("dump-to", {address: "0x1"}, 11, null)'))
        self.assertIn('reason', call('resolve("swap-with", {address: "0x1"}, 0, null)'))

    def test_dump_produces_one_move_carrying_the_workspace_number(self):
        result = call('resolve("dump-to", {address: "0x1a2b"}, 4, {activeWindow: {address: "0x1a2b"}})')
        self.assertEqual(['move 4'], result['steps'])

    def test_every_step_is_one_of_the_three_the_adapter_knows(self):
        """The adapter switches on these strings; an invented one would be dropped."""
        for action in ('close', 'focus', 'dump-to', 'swap-with'):
            for workspace in (1, 5, 10):
                with self.subTest(action=action, workspace=workspace):
                    steps = call(f'resolve("{action}", {{address: "0x1"}}, {workspace}, null)').get('steps', [])
                    for step in steps:
                        self.assertRegex(step, r'^(focus|close|move \d+|swap \d+)$')

    def test_a_swap_lists_what_leaves_and_where_it_goes(self):
        windows = [{'address': '0x2'}, {'address': '0x3'}, {'address': '0x1'}]
        result = call('swapWith({address: "0x1"}, 5, JSON.parse(%s), 1)' % json.dumps(json.dumps(windows)))
        self.assertEqual([{'address': '0x2'}, {'address': '0x3'}], result['outgoing'])
        self.assertEqual(5, result['incomingWorkspace'])
        self.assertEqual(1, result['outgoingWorkspace'])

    def test_swap_stops_at_thirty_two_windows_and_refuses_a_bad_range(self):
        many = [{'address': '0x%x' % (index + 2)} for index in range(60)]
        result = call('swapWith({address: "0x1"}, 5, JSON.parse(%s), 1)' % json.dumps(json.dumps(many)))
        self.assertEqual(32, len(result['outgoing']))
        self.assertIsNone(call('swapWith({address: "0x1"}, 5, [], 0)'))

    def test_the_module_names_the_limitation_it_was_written_for(self):
        """A future reader must not "restore" the address-targeted form as a fix."""
        source = ACTIONS.read_text(encoding='utf-8')
        self.assertIn('no\n// address-targeted window dispatcher', source)
        self.assertIn('LuaBindingsDispatchers.cpp', source)
        self.assertNotIn('closewindow address:', source)


class TheQmlSurfaceIsPureAndSmall(unittest.TestCase):
    def test_no_shell_import_and_no_colour_literal(self):
        for path in sorted(OVERVIEW.iterdir()):
            if path.suffix not in ('.qml', '.js'):
                continue
            with self.subTest(path=path.name):
                text = path.read_text(encoding='utf-8')
                self.assertNotIn('import Quickshell', text)
                self.assertNotRegex(text, r'"#[0-9a-fA-F]{3,8}"')
                self.assertLess(len(text.splitlines()), 400)
                self.assertIn('Copyright (C) 2026 Safari', text)

    def test_the_two_variants_the_pack_may_name_are_both_supported(self):
        text = (OVERVIEW / 'OverviewGrid.qml').read_text(encoding='utf-8')
        self.assertIn('"grid-bordered"', text)
        self.assertIn('"grid-plain"', text)

    def test_search_is_case_insensitive_and_matches_class(self):
        text = (OVERVIEW / 'PureOverview.qml').read_text(encoding='utf-8')
        self.assertIn('toLocaleLowerCase', text)
        self.assertIn('wayland && window.wayland.appId', text)


class TheFakeCompositorSeesTheRightCalls(unittest.TestCase):
    """One offscreen run per recorded sequence."""

    def setUp(self):
        if qml_engine.ENGINE_UNAVAILABLE:
            self.skipTest(qml_engine.ENGINE_UNAVAILABLE)

    def run_harness(self, function: str):
        command = [sys.executable, '-c', qml_engine.DRIVER, str(qml_engine.STUBS),
                   str(qml_engine.HARNESSES / HARNESS), function]
        result = subprocess.run(command, capture_output=True, text=True,
                                env=qml_engine.engine_environment(), timeout=180)
        lines = [line for line in result.stdout.splitlines() if line.startswith('{')]
        self.assertTrue(lines, result.stdout + result.stderr)
        return json.loads(lines[-1])

    def assert_ok(self, function: str):
        payload = self.run_harness(function)
        self.assertEqual('ok', payload.get('result'), payload.get('call_error'))

    def test_a_click_asks_for_focus_on_that_window(self):
        self.assert_ok('focusRequest')

    def test_closing_an_unfocused_window_focuses_then_closes(self):
        self.assert_ok('closeUnfocusedWindow')

    def test_closing_the_focused_window_does_not_focus_twice(self):
        self.assert_ok('closeFocusedWindow')

    def test_dump_emits_one_move_with_the_chosen_workspace(self):
        self.assert_ok('dumpToWorkspace')

    def test_swap_emits_one_swap_with_the_chosen_workspace(self):
        self.assert_ok('swapWithWorkspace')

    def test_an_out_of_range_workspace_never_reaches_the_compositor(self):
        self.assert_ok('refusesOutOfRange')

    def test_a_window_without_an_address_is_refused_in_words(self):
        self.assert_ok('refusesUnknownWindow')

    def test_keyboard_selection_and_activation_agree_with_the_grid(self):
        self.assert_ok('workspaceSelection')

    def test_search_filters_by_title_and_by_class(self):
        self.assert_ok('searchFilters')

    def test_the_harness_can_fail(self):
        """A harness that cannot report a wrong sequence proves nothing about the right one."""
        harness = (qml_engine.HARNESSES / HARNESS).read_text(encoding='utf-8')
        for message in ('close on an unfocused window produced',
                        'an out-of-range workspace was accepted',
                        'focus request was',
                        'dump produced'):
            with self.subTest(message=message):
                self.assertIn(message, harness)


class TheGridMathStillHolds(unittest.TestCase):
    """`runtime/overview.js` already had tests; these pin the parts the surface relies on."""

    def test_ten_tiles_and_no_overlap(self):
        script = f'''
            const o = require({json.dumps(str(ROOT / "iarch/shell/runtime/overview.js"))});
            const cells = o.grid(1600, 900, 12);
            console.log(JSON.stringify({{count: cells.length, first: cells[0], last: cells[9]}}));
        '''
        result = subprocess.run([node(), '-e', script], capture_output=True, text=True, timeout=60)
        payload = json.loads(result.stdout)
        self.assertEqual(10, payload['count'])
        self.assertEqual(1, payload['first']['workspace'])
        self.assertEqual(10, payload['last']['workspace'])
        self.assertLessEqual(payload['last']['x'] + payload['last']['width'], 1600)

    def test_a_window_outside_its_monitor_produces_no_rectangle(self):
        script = f'''
            const o = require({json.dumps(str(ROOT / "iarch/shell/runtime/overview.js"))});
            console.log(JSON.stringify(o.windowRect({{x:0,y:0,width:100,height:100}},
                                                   {{x:500,y:500,width:10,height:10}},
                                                   {{x:0,y:0,width:50,height:50}})));
        '''
        result = subprocess.run([node(), '-e', script], capture_output=True, text=True, timeout=60)
        self.assertEqual('null', result.stdout.strip())

    def test_a_window_filling_its_monitor_keeps_its_aspect_ratio(self):
        """A tiled full-screen window is scaled uniformly, not stretched.

        The tile is 300x160 and the monitor 1920x1080, so the height is the binding
        dimension: 1080 * (160/1080) = 160 tall and 1920 * (160/1080) = 284.44 wide.
        A stretched rectangle would fill 300x160 and misrepresent every window shape.
        """
        script = f'''
            const o = require({json.dumps(str(ROOT / "iarch/shell/runtime/overview.js"))});
            console.log(JSON.stringify(o.windowRect({{x:0,y:0,width:1920,height:1080}},
                                                   {{x:0,y:0,width:1920,height:1080}},
                                                   {{x:10,y:20,width:300,height:160}})));
        '''
        result = subprocess.run([node(), '-e', script], capture_output=True, text=True, timeout=60)
        rect = json.loads(result.stdout)
        self.assertAlmostEqual(160, rect['height'], places=3)
        self.assertAlmostEqual(1920 * (160 / 1080), rect['width'], places=3)
        self.assertLessEqual(rect['width'], 300)


if __name__ == '__main__':
    unittest.main()
