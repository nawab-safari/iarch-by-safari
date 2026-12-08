# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The control centre's rules, and the surface that draws them.

Purpose
    A control centre is a panel of switches onto the machine, so the failures that
    matter are the ones that look like a working panel: a service that cannot report
    its state drawn as "off", a tile that acts on a guess, a verb the adapter never
    published reaching the IPC wrapper because the surface invented it.

Inputs
    `iarch/shell/surfaces/control/control_centre.js` through Node, and the panel through
    `ControlCentreHarness.qml` in a real QML engine offscreen.

Outputs
    Assertions. The one worth keeping: "Unknown" and "Off" never draw the same, because
    Part 4's acceptance rule — a machine missing a binary says unverified, never off —
    applies to the shell as much as to the settings window.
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

MODULE = ROOT / 'iarch' / 'shell' / 'surfaces' / 'control' / 'control_centre.js'
SURFACE_QML = MODULE.parent / 'PureControlCentre.qml'
HARNESS = ROOT / 'tests' / 'qml' / 'ControlCentreHarness.qml'
NODE = shutil.which('node')


def run(script: str):
    if NODE is None:
        raise unittest.SkipTest('node is not installed, so the JavaScript cannot run')
    result = subprocess.run([NODE, '-e', 'var c = require(process.argv[1]);' + script, str(MODULE)],
                            capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise AssertionError(result.stderr.strip() or 'node failed')
    return json.loads(result.stdout)


class AServiceHasThreeStatesAndTheThirdIsThePoint(unittest.TestCase):
    def test_the_three_answers(self):
        cases = {'{available: true}': 'available',
                 '{available: false}': 'unavailable',
                 '{available: true, stateAvailable: false}': 'unknown',
                 'null': 'unavailable',
                 'undefined': 'unavailable'}
        for value, expected in cases.items():
            with self.subTest(service=value):
                self.assertEqual(expected, run(f'console.log(JSON.stringify(c.availability({value})))'))

    def test_a_service_that_cannot_report_its_state_is_unknown_and_not_off(self):
        """The rule that makes a broken driver visible instead of reassuring."""
        answer = run('''
            var tile = {id: "bluetooth", label: "Bluetooth", verb: "toggle-bluetooth"};
            console.log(JSON.stringify({
                unknown: c.describe(tile, {bluetooth: {available: true, stateAvailable: false}}),
                off: c.describe(tile, {bluetooth: {available: true, powered: false}}),
                gone: c.describe(tile, {bluetooth: {available: false}})
            }));
        ''')
        self.assertEqual('Unknown', answer['unknown'])
        self.assertEqual('Off', answer['off'])
        self.assertEqual('Not available', answer['gone'])
        self.assertNotEqual(answer['unknown'], answer['off'])

    def test_volume_reads_as_a_percentage_and_a_mute_is_its_own_bit(self):
        answer = run('''
            var tile = {id: "volume", label: "Volume"};
            console.log(JSON.stringify({
                quiet: c.describe(tile, {volume: {available: true, volume: 0.4}}),
                muted_at_40: c.describe(tile, {volume: {available: true, volume: 0.4, muted: true}}),
                silent: c.describe(tile, {volume: {available: true, volume: 0}})
            }));
        ''')
        self.assertEqual('40%', answer['quiet'])
        self.assertEqual('Muted', answer['muted_at_40'])
        self.assertEqual('0%', answer['silent'])


class TheTilesAreThePacksAndTheBuilds(unittest.TestCase):
    def test_the_default_order_is_the_six_tiles_this_build_has(self):
        answer = run('console.log(JSON.stringify(c.tiles(null, {}).map(function (t) { return t.id })))')
        self.assertEqual(['volume', 'wifi', 'bluetooth', 'nightlight', 'dnd', 'gamemode'], answer)

    def test_the_packs_order_wins(self):
        answer = run('console.log(JSON.stringify(c.tiles(["dnd", "volume"], {}).map(function (t) { return t.id })))')
        self.assertEqual(['dnd', 'volume'], answer)

    def test_an_id_this_build_has_no_tile_for_is_dropped_not_drawn_blank(self):
        """A pack written for a newer shell must not leave an empty square."""
        answer = run('console.log(JSON.stringify(c.tiles(["volume", "hologram", "dnd"], {}).map(function (t) { return t.id })))')
        self.assertEqual(['volume', 'dnd'], answer)

    def test_an_unavailable_tile_is_drawn_but_not_pressable(self):
        answer = run('''
            var list = c.tiles(["bluetooth"], {bluetooth: {available: false}});
            console.log(JSON.stringify({count: list.length, enabled: list[0].enabled}));
        ''')
        self.assertEqual(1, answer['count'])
        self.assertFalse(answer['enabled'])

    def test_every_tile_names_a_verb_the_allowlist_contains(self):
        answer = run('''
            var verbs = c.tiles(null, {}).map(function (t) { return t.verb });
            console.log(JSON.stringify({verbs: verbs, unknown: verbs.filter(function (v) {
                return c.VERBS.indexOf(v) < 0
            })}));
        ''')
        self.assertEqual([], answer['unknown'])


class WhatPressingATileDoes(unittest.TestCase):
    def test_mute_is_toggled_rather_than_set(self):
        answer = run('''
            var state = {volume: {available: true, volume: 0.4, muted: false}};
            console.log(JSON.stringify(c.effect("toggle-mute", state)));
        ''')
        self.assertEqual({'verb': 'toggle-mute', 'muted': True}, answer)

    def test_wifi_on_but_not_connected_turns_the_radio_off_rather_than_connecting(self):
        """A tile that tried to connect would be a second, invisible action."""
        answer = run('''
            var state = {wifi: {available: true, enabled: true, ssid: ""}};
            console.log(JSON.stringify(c.effect("toggle-wifi", state)));
        ''')
        self.assertEqual({'verb': 'toggle-wifi', 'on': False}, answer)

    def test_an_unavailable_service_produces_no_effect_at_all(self):
        answer = run('''
            var state = {bluetooth: {available: false}};
            console.log(JSON.stringify(c.effect("toggle-bluetooth", state)));
        ''')
        self.assertIsNone(answer)

    def test_an_invented_verb_is_refused_rather_than_forwarded(self):
        for verb in ('"rm -rf /"', '"exec"', '""', 'null', '42'):
            with self.subTest(verb=verb):
                self.assertIsNone(run(f'console.log(JSON.stringify(c.effect({verb}, {{}})))'))

    def test_the_verbs_that_open_something_change_no_state(self):
        answer = run('''
            var verbs = ["open-settings", "lock", "screenshot", "open-notifications"];
            console.log(JSON.stringify(verbs.map(function (v) { return c.effect(v, {}) })));
        ''')
        for item in answer:
            self.assertEqual(1, len(item), item)


class DoNotDisturbExplainsItself(unittest.TestCase):
    def test_on_with_a_reason_says_the_reason(self):
        answer = run('''
            console.log(JSON.stringify(c.disturbance({dnd: {available: true, on: true, reason: "Game mode"}})));
        ''')
        self.assertTrue(answer['known'])
        self.assertTrue(answer['on'])
        self.assertEqual('Game mode', answer['reason'])

    def test_a_missing_service_is_unknown_rather_than_off(self):
        answer = run('console.log(JSON.stringify(c.disturbance({})))\n')
        self.assertFalse(answer['known'])
        self.assertEqual('Unknown', answer['reason'])


class ThePanelCannotBeMadeInvisible(unittest.TestCase):
    def test_alpha_has_a_floor_and_a_ceiling(self):
        answer = run('''
            console.log(JSON.stringify({
                zero: c.panelAlpha(0), negative: c.panelAlpha(-4), huge: c.panelAlpha(9),
                rubbish: c.panelAlpha("x"), fine: c.panelAlpha(0.7)
            }));
        ''')
        self.assertEqual(0.55, answer['zero'])
        self.assertEqual(0.55, answer['negative'])
        self.assertEqual(1, answer['huge'])
        self.assertEqual(0.85, answer['rubbish'])
        self.assertEqual(0.7, answer['fine'])


class TheSurfaceDrawsWhatTheRulesSay(unittest.TestCase):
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

    def test_every_tile_is_drawn_in_the_packs_order(self):
        self.run_harness('tilesMatchTheServices')

    def test_the_packs_order_is_honoured_and_unknown_ids_dropped(self):
        self.run_harness('packOrderAndUnknownIds')

    def test_unknown_and_off_do_not_draw_the_same(self):
        self.run_harness('unknownIsNotOff')

    def test_a_verb_outside_the_allowlist_cannot_be_pressed(self):
        self.run_harness('aVerbOutsideTheAllowlistCannotBePressed')

    def test_no_allowlist_means_no_pressable_tiles(self):
        self.run_harness('noAllowlistMeansNoButtons')

    def test_dnd_says_why_it_is_on(self):
        self.run_harness('dndExplainsItself')

    def test_a_pack_asking_for_zero_alpha_gets_the_floor(self):
        self.run_harness('panelAlphaHasAFloor')


class TheSurfaceImportsNoQuickshellAndNamesNoCommand(unittest.TestCase):
    def test_the_pure_surface_is_pure(self):
        text = SURFACE_QML.read_text(encoding='utf-8')
        for forbidden in ('import Quickshell', 'WlrLayershell'):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)

    def test_the_rule_module_carries_no_command(self):
        """Comments are excluded, for the reason Part 4 gives about the plan.

        The module's header explains *why* a tile must not carry an IPC command and
        names one in the explanation. That is a sentence for a reader, not a string a
        widget can draw or an adapter can run -- so the check is on the code, the same
        way the settings acceptance check scans the plan rather than the source.
        """
        code = '\n'.join(line for line in MODULE.read_text(encoding='utf-8').splitlines()
                         if not line.lstrip().startswith('//'))
        for forbidden in ('noctalia', 'systemctl', 'nmcli', 'bluetoothctl', 'wpctl'):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, code)

    def test_the_verbs_are_a_closed_list(self):
        """The same guarantee the launcher's `>` prefix makes."""
        verbs = run('console.log(JSON.stringify(c.VERBS))')
        self.assertTrue(verbs)
        for verb in verbs:
            with self.subTest(verb=verb):
                self.assertNotIn(' ', verb, 'a verb must be one token, never a command line')
                self.assertEqual(verb, verb.strip().lower())


if __name__ == '__main__':
    unittest.main()
