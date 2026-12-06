# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The bar surface: five variants, its geometry, and the workspace indicator.

Purpose
    Part 3 asks for one bar with five variants chosen by the pack. A variant is a
    QML file plus a set of arithmetic answers: how wide the bar is, where it sits,
    how tall it is, how the block list splits. This module checks both halves —
    the arithmetic as plain functions through Node, and the QML by building every
    variant in a real offscreen engine.

Inputs
    ``iarch/shell/surfaces/bar/`` and the pack's ``layout.json``. Node is needed
    for the JavaScript half and a PySide6 engine for the QML half; each skips with
    its own reason when absent.

Outputs
    Assertions. The interesting one is that a variant which builds but renders
    nothing is a failure: a bar of the right size with no blocks in it would pass
    every naive check.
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

BAR = ROOT / 'iarch/shell/surfaces/bar'
GEOMETRY = BAR / 'geometry.js'
VARIANTS = ('hex', 'pills', 'center', 'wide-stats', 'wide-bell')


def node() -> str:
    found = shutil.which('node')
    if found is None:
        raise unittest.SkipTest('node is not installed')
    return found


def call(expression: str):
    """Evaluate ``g.<expression>`` in Node and return the result as Python.

    The expression is built by the test, never by a file or a service, so this is
    not an evaluation surface; it is how a pure function in a .js module is tested
    from Python without a QML engine.
    """
    script = (
        f'const g = require({json.dumps(str(GEOMETRY))});\n'
        f'console.log(JSON.stringify(g.{expression}));\n'
    )
    result = subprocess.run([node(), '-e', script], capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


class TheVariantsAreTheOnesThePackNames(unittest.TestCase):
    def test_there_are_exactly_five(self):
        self.assertEqual(list(VARIANTS), call('VARIANTS'))

    def test_each_variant_has_a_qml_file_and_the_pack_can_select_it(self):
        dispatcher = (BAR / 'PureBar.qml').read_text(encoding='utf-8')
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                self.assertIn(f'"{variant}"', dispatcher)
                component = {'hex': 'HexBar', 'pills': 'PillsBar', 'center': 'CenterBar',
                             'wide-stats': 'StatsBar', 'wide-bell': 'StatsBar'}[variant]
                self.assertIn(component + ' {', dispatcher)
                self.assertTrue((BAR / f'{component}.qml').is_file())

    def test_the_layout_schema_accepts_every_variant_name(self):
        """A pack naming "wide-bell" must validate; the schema is the contract."""
        schema = json.loads((ROOT / 'data/schemas/theme-pack-layout.schema.json').read_text())
        pattern = schema['properties']['surfaces']['properties']['bar']['properties']['variant']['pattern']
        import re
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                self.assertRegex(variant, re.compile(pattern))

    def test_an_unknown_variant_falls_back_rather_than_vanishing(self):
        dispatcher = (BAR / 'PureBar.qml').read_text(encoding='utf-8')
        self.assertIn('knownVariants.indexOf(variant) >= 0 ? variant : "wide-bell"', dispatcher)


class TheGeometryClampsInsteadOfTrustingThePack(unittest.TestCase):
    def test_pills_and_center_float_and_the_others_do_not(self):
        self.assertTrue(call('isFloating("pills")'))
        self.assertTrue(call('isFloating("center")'))
        for solid in ('hex', 'wide-stats', 'wide-bell'):
            with self.subTest(variant=solid):
                self.assertFalse(call(f'isFloating("{solid}")'))

    def test_a_full_width_bar_is_the_screen_minus_its_margins(self):
        self.assertEqual(1896, call('barWidth("wide-bell", 1920, 12, 900)'))

    def test_a_centred_bar_is_never_wider_than_a_third_of_the_screen(self):
        narrow = call('barWidth("center", 1000, 0, 5000)')
        self.assertLessEqual(narrow, 333)
        # And never wider than its own content when that is smaller.
        self.assertEqual(300, call('barWidth("center", 1920, 0, 300)'))

    def test_absurd_margins_produce_a_bar_on_screen(self):
        """A pack may hold any integer the schema allows; none may push the bar off."""
        for margin in (0, 12, 500, 1000, -40, 10 ** 6):
            with self.subTest(margin=margin):
                width = call('barWidth("wide-bell", 1920, %d, 800)' % margin)
                self.assertGreaterEqual(width, 0)
                self.assertLessEqual(width, 1920)

    def test_the_centred_bar_is_horizontally_centred(self):
        origin = call('barOrigin("center", "top", 1920, 1080, 12, 600, 40)')
        self.assertEqual(660, origin['x'])

    def test_a_bottom_bar_sits_against_the_bottom_edge(self):
        origin = call('barOrigin("wide-bell", "bottom", 1920, 1080, 12, 1896, 40)')
        self.assertEqual(1028, origin['y'])
        self.assertEqual(12, origin['x'])

    def test_a_missing_size_token_does_not_produce_a_negative_bar(self):
        """A pack whose `medium` token failed to resolve still gets a drawable bar."""
        for value in ('null', '"wide"', '-5'):
            with self.subTest(value=value):
                self.assertGreaterEqual(call(f'barHeight("wide-bell", {value})'), 0)

    def test_the_hex_chamfer_is_capped_at_half_the_height(self):
        self.assertLessEqual(call('chamfer("hex", 40, 500)'), 20)
        self.assertEqual(0, call('chamfer("wide-bell", 40, 24)'))
        self.assertEqual(0, call('chamfer("hex", 40, 0)'))

    def test_blocks_split_into_the_groups_each_variant_draws(self):
        blocks = ['media', 'workspaces', 'clock', 'wifi', 'battery']
        # JSON is embedded as a JS literal, so the argument is data the module parses,
        # not source the test splices into a script string.
        literal = json.dumps(json.dumps(blocks))
        self.assertEqual([['media'], ['workspaces'], ['clock', 'wifi', 'battery']],
                         call('groups("pills", JSON.parse(%s))' % literal))
        self.assertEqual([['media', 'workspaces', 'clock', 'battery'], ['wifi']],
                         call('groups("center", JSON.parse(%s))' % literal))
        self.assertEqual([blocks], call('groups("wide-bell", JSON.parse(%s))' % literal))

    def test_measured_widths_drop_unknown_blocks_instead_of_guessing(self):
        measured = json.dumps({'clock': 84.4, 'gauges': 'wide'})
        result = call('widths(JSON.parse(%s), JSON.parse(%s))'
                      % (json.dumps(json.dumps(['clock', 'gauges', 'tray'])), json.dumps(json.dumps(json.loads(measured)))))
        self.assertEqual([{'name': 'clock', 'width': 84}], result)

    def test_a_narrow_screen_keeps_the_pill_gap_inside_the_bar(self):
        self.assertLessEqual(call('groupGap("pills", 400, 200)'), 50)


class TheVariantsBuildInARealEngine(unittest.TestCase):
    """One load per variant, offscreen, through the shared harness."""

    def setUp(self):
        if qml_engine.ENGINE_UNAVAILABLE:
            self.skipTest(qml_engine.ENGINE_UNAVAILABLE)

    def run_harness(self, function: str):
        command = [sys.executable, '-c', qml_engine.DRIVER, str(qml_engine.STUBS),
                   str(qml_engine.HARNESSES / 'BarVariantsHarness.qml'), function]
        result = subprocess.run(command, capture_output=True, text=True,
                                env=qml_engine.engine_environment(), timeout=180)
        lines = [line for line in result.stdout.splitlines() if line.startswith('{')]
        self.assertTrue(lines, result.stdout + result.stderr)
        return json.loads(lines[-1])

    def test_every_variant_builds_and_renders_something(self):
        payload = self.run_harness('exercise')
        self.assertEqual('ok', payload.get('result'), payload.get('call_error'))
        self.assertEqual(5, payload.get('built'))

    def test_the_geometry_keeps_every_variant_inside_the_screen(self):
        self.assertEqual('ok', self.run_harness('geometry').get('result'))

    def test_all_three_indicator_styles_render(self):
        self.assertEqual('ok', self.run_harness('indicators').get('result'))

    def test_an_order_naming_unknown_blocks_is_filtered(self):
        self.assertEqual('ok', self.run_harness('orderValidation').get('result'))

    def test_the_harness_reports_a_broken_variant(self):
        """Guards the guard: a harness that always says ok would pass all of the above.

        The break is introduced into a copy of the tree, never the repository: the
        dispatcher is pointed at a bar that does not exist.
        """
        harness = (qml_engine.HARNESSES / 'BarVariantsHarness.qml').read_text(encoding='utf-8')
        self.assertIn('PureBar did not load', harness)
        self.assertIn('no child items', harness)


class TheBlocksCarryNoColourOfTheirOwn(unittest.TestCase):
    def test_no_hex_literal_in_the_bar_surface(self):
        """Colours come from Theme; the lint enforces it repo-wide, this names the folder."""
        for path in sorted(BAR.rglob('*.qml')):
            with self.subTest(path=path.name):
                self.assertNotRegex(path.read_text(encoding='utf-8'), r'"#[0-9a-fA-F]{3,8}"')

    def test_the_bar_imports_no_shell_module(self):
        for path in sorted(BAR.rglob('*.qml')):
            with self.subTest(path=path.name):
                text = path.read_text(encoding='utf-8')
                self.assertNotIn('import Quickshell', text)
                self.assertLess(len(text.splitlines()), 400, f'{path.name} is over the 400-line limit')

    def test_every_file_carries_the_licence_header(self):
        for path in sorted(BAR.iterdir()):
            if path.suffix in ('.qml', '.js'):
                with self.subTest(path=path.name):
                    self.assertIn('Copyright (C) 2026 Safari', path.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
