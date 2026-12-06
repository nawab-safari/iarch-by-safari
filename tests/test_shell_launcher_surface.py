# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The launcher surface: prefix routing, emoji, ranked rows and what Enter does.

Purpose
    Part 3 asks for a search-first launcher with a calculator that never evaluates,
    unit conversion, clipboard, emoji, a web search and a `>` prefix for system
    actions, in two variants. The dangerous parts are the prefix router (which
    decides whether a string reaches a dispatcher) and the activation map (which
    decides whether Enter launches, copies or runs something).

Inputs
    ``iarch/lib/launcher_modes.py``, ``launcher_emoji.py``, the existing
    ``launcher_math``/``launcher_search``, and the QML in
    ``iarch/shell/surfaces/launcher/``.

Outputs
    Assertions, plus a check that the routing the *helper* performs is the same
    routing the *view* displays: the two halves are separate processes and would
    otherwise be free to disagree.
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
from iarch.lib.launcher_modes import MAX_QUERY, route, web_url  # noqa: E402
from iarch.lib import launcher_emoji, launcher_clipboard  # noqa: E402

LAUNCHER = ROOT / 'iarch/shell/surfaces/launcher'
HELPER = ROOT / 'iarch/cli/shell_launcher.py'


def node() -> str:
    found = shutil.which('node')
    if found is None:
        raise unittest.SkipTest('node is not installed')
    return found


def model(expression: str):
    script = (f'const m = require({json.dumps(str(LAUNCHER / "launcher_model.js"))});\n'
              f'console.log(JSON.stringify(m.{expression}));')
    result = subprocess.run([node(), '-e', script], capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


def helper(request: dict) -> dict:
    """Run one request through the real helper process, as QML does."""
    result = subprocess.run([sys.executable, str(HELPER)], input=json.dumps(request),
                            capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


class TheRouterDecidesWhatIsTyped(unittest.TestCase):
    COMMANDS = ('lock', 'reload', 'suspend')

    def test_an_application_name_is_a_search(self):
        self.assertEqual('search', route('firefox', self.COMMANDS).mode)

    def test_arithmetic_is_a_calculation_and_a_bare_number_is_not(self):
        for expression in ('2+2', '10/4', '(3+4)*2', '2^10', '-5'):
            with self.subTest(expression=expression):
                self.assertEqual('calculator', route(expression, self.COMMANDS).mode)
        # A bare number is a search for that number: echoing "42" back as "42" is
        # not a calculation anyone asked for.
        self.assertEqual('search', route('42', self.COMMANDS).mode)

    def test_a_conversion_names_both_units(self):
        routed = route('5 km to mi', self.COMMANDS)
        self.assertEqual('conversion', routed.mode)
        self.assertEqual('5 km → mi', routed.label)
        self.assertEqual('conversion', route('12 in in cm', self.COMMANDS).mode)

    def test_a_known_system_verb_is_a_system_action(self):
        routed = route('> lock', self.COMMANDS)
        self.assertEqual('system', routed.mode)
        self.assertEqual('lock', routed.argument)

    def test_an_unknown_system_verb_is_never_a_system_action(self):
        """The security property: a word this build does not have cannot be run."""
        for text in ('> rm -rf /', '> shutdown', '>sudo'):
            with self.subTest(text=text):
                self.assertNotEqual('system', route(text, self.COMMANDS).mode)

    def test_a_bare_prefix_is_still_being_typed(self):
        routed = route('>', self.COMMANDS)
        self.assertEqual('system', routed.mode)
        self.assertEqual('', routed.argument)

    def test_emoji_need_a_colon_and_a_name(self):
        self.assertEqual('emoji', route(':rocket', self.COMMANDS).mode)
        self.assertEqual('rocket', route(':rocket', self.COMMANDS).argument)
        self.assertNotEqual('emoji', route(':', self.COMMANDS).mode)
        self.assertNotEqual('emoji', route(':two words', self.COMMANDS).mode)

    def test_web_search_only_exists_when_an_engine_is_configured(self):
        engine = 'https://example.invalid/?q={query}'
        self.assertEqual('web', route('?hyprland', self.COMMANDS, engine).mode)
        # With no engine the same text must not claim it can search the web.
        self.assertNotEqual('web', route('?hyprland', self.COMMANDS).mode)
        self.assertNotEqual('web', route('? hyprland', self.COMMANDS, engine).mode)

    def test_an_over_long_query_is_refused_rather_than_truncated(self):
        with self.assertRaises(ValueError):
            route('a' * (MAX_QUERY + 1), self.COMMANDS)

    def test_the_modes_are_a_closed_set(self):
        for text in ('', 'x', '2+2', '5 km to mi', ':fire', '>lock', '?q'):
            with self.subTest(text=text):
                self.assertIn(route(text, self.COMMANDS, 'https://e.invalid/?q={query}').mode,
                              ('application', 'calculator', 'conversion', 'emoji', 'system', 'web', 'search'))


class TheClipboardIsOptionalAndByteExact(unittest.TestCase):
    """cliphist is not in this installer's package list, so absence is a normal state."""

    def test_the_listing_format_is_id_tab_preview(self):
        entries = launcher_clipboard.parse_listing('12\tgit status\n11\t/mnt/c/dir\n')
        self.assertEqual([{'id': '12', 'preview': 'git status', 'kind': 'text'},
                          {'id': '11', 'preview': '/mnt/c/dir', 'kind': 'text'}], entries)

    def test_a_preview_containing_a_newline_joins_its_entry(self):
        entries = launcher_clipboard.parse_listing('7\tfirst line\nsecond line\n6\tafter\n')
        self.assertEqual(2, len(entries))
        self.assertEqual('first line second line', entries[0]['preview'])

    def test_an_image_entry_is_labelled_not_decoded(self):
        entries = launcher_clipboard.parse_listing('9\t[[ binary data 45 KiB png 800x600 ]]\n')
        self.assertEqual('image', entries[0]['kind'])

    def test_previews_are_truncated_before_they_reach_a_view(self):
        entries = launcher_clipboard.parse_listing('1\t' + 'x' * 500 + '\n')
        self.assertEqual(launcher_clipboard.MAX_PREVIEW, len(entries[0]['preview']))

    def test_garbage_lines_do_not_become_entries(self):
        self.assertEqual([], launcher_clipboard.parse_listing('no id here\nalso none\n'))

    def test_ids_must_be_numeric_before_reaching_a_process(self):
        for bad in ('../etc/passwd', '12; rm -rf /', '', None, 12):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    launcher_clipboard.decode(bad)

    def test_absence_is_reported_as_no_entries_not_as_a_failure(self):
        # The helper on this machine has no cliphist; it must say so, not crash.
        response = helper({'action': 'clipboard-list'})
        self.assertIn('available', response)
        self.assertIsInstance(response['entries'], list)

    def test_filtering_is_case_insensitive_and_keeps_order(self):
        entries = [{'id': '1', 'preview': 'Git status', 'kind': 'text'},
                   {'id': '2', 'preview': 'make install', 'kind': 'text'}]
        self.assertEqual(['1'], [e['id'] for e in launcher_clipboard.filter_entries(entries, 'GIT')])
        self.assertEqual(['1', '2'], [e['id'] for e in launcher_clipboard.filter_entries(entries, '')])

    def test_the_router_opens_the_history_on_a_semicolon(self):
        self.assertEqual('clipboard', route(';', ()).mode)
        routed = route(';git', ())
        self.assertEqual('clipboard', routed.mode)
        self.assertEqual('git', routed.argument)

    def test_the_model_tells_absent_cliphist_from_an_empty_history(self):
        absent = model('build({mode: "clipboard", argument: ""}, {clipboard: null})')
        self.assertIn('cliphist', absent[0]['title'])
        empty = model('build({mode: "clipboard", argument: ""}, {clipboard: []})')
        self.assertIn('Nothing has been copied', empty[0]['title'])
        self.assertNotEqual(absent[0]['title'], empty[0]['title'])

    def test_a_clipboard_row_restores_rather_than_launches(self):
        rows = model('build({mode: "clipboard", argument: ""}, {clipboard: [{id: "3", preview: "hi", kind: "text"}]})')
        self.assertEqual('clipboard', model('activation(JSON.parse(%s), 0).action' % json.dumps(json.dumps(rows))))
        self.assertEqual('3', rows[0]['id'])


class TheWebUrlIsValidated(unittest.TestCase):
    def test_a_template_must_be_https_and_carry_the_query(self):
        self.assertEqual('https://e.invalid/?q=a+b',
                         web_url('https://e.invalid/?q={query}', 'a b'))
        for template in ('http://e.invalid/?q={query}', 'https://e.invalid/?q=', '', None):
            with self.subTest(template=template):
                with self.assertRaises(ValueError):
                    web_url(template, 'x')

    def test_the_query_is_escaped(self):
        url = web_url('https://e.invalid/?q={query}', 'a&b=c?d')
        self.assertNotIn('&b', url)
        self.assertNotIn('?d', url)


class TheEmojiTableIsLocalAndBounded(unittest.TestCase):
    def test_exact_prefix_synonym_and_subsequence_all_match(self):
        self.assertEqual('fire', launcher_emoji.search('fire')[0]['name'])
        self.assertEqual('lock', launcher_emoji.search('lock')[0]['name'])
        self.assertIn('thumbsup', [item['name'] for item in launcher_emoji.search('yes')])
        self.assertIn('thumbsup', [item['name'] for item in launcher_emoji.search('thmb')])

    def test_an_unknown_name_returns_nothing_rather_than_everything(self):
        self.assertEqual([], launcher_emoji.search('zzzzqqq'))

    def test_limits_are_enforced(self):
        self.assertLessEqual(len(launcher_emoji.search('', 5)), 5)
        for bad in (-1, 999, 1.5, True):
            with self.subTest(limit=bad):
                with self.assertRaises(ValueError):
                    launcher_emoji.search('a', bad)

    def test_every_entry_has_a_single_character_and_no_duplicates(self):
        names = list(launcher_emoji._EMOJI)
        self.assertEqual(len(names), len(set(names)))
        for name, (character, keywords) in launcher_emoji._EMOJI.items():
            with self.subTest(name=name):
                self.assertTrue(character.strip())
                self.assertLessEqual(len(character), 4, f'{name} is not one grapheme cluster')
                self.assertTrue(keywords)


class TheHelperRoutesTheSameWayTheViewDisplays(unittest.TestCase):
    """Two processes, one answer: the helper classifies, the view shows it."""

    def test_the_helper_returns_the_route_the_library_computes(self):
        response = helper({'action': 'route', 'query': '5 km to mi',
                           'commands': ['lock'], 'engine': ''})
        self.assertEqual('conversion', response['mode'])
        self.assertEqual('5 km → mi', response['label'])
        self.assertEqual('conversion', route('5 km to mi', ('lock',)).mode)

    def test_the_helper_serves_emoji_and_urls(self):
        emoji = helper({'action': 'emoji', 'query': 'fire', 'limit': 3})
        self.assertTrue(any(item['name'] == 'fire' for item in emoji['results']))
        url = helper({'action': 'web-url', 'template': 'https://e.invalid/?q={query}', 'query': 'a b'})
        self.assertEqual('https://e.invalid/?q=a+b', url['url'])

    def test_the_helper_still_refuses_an_invalid_request(self):
        result = subprocess.run([sys.executable, str(HELPER)], input=json.dumps({'action': 'route'}),
                                capture_output=True, text=True, timeout=120)
        self.assertNotEqual(0, result.returncode)
        self.assertIn('launcher:', result.stderr)


class TheRowsHaveOneActionEach(unittest.TestCase):
    def test_applications_are_launched_and_answers_are_copied(self):
        rows = model('build({mode: "application", argument: "f"}, {applications: [{id: "a.desktop", name: "A"}]})')
        self.assertEqual('launch', model('activation(JSON.parse(%s), 0).action' % json.dumps(json.dumps(rows))))
        answer = model('build({mode: "calculator", argument: "2+2"}, {answer: "4"})')
        self.assertEqual('copy', model('activation(JSON.parse(%s), 0).action' % json.dumps(json.dumps(answer))))

    def test_the_action_map_covers_every_kind(self):
        kinds = model('KINDS')
        actions = model('ACTIONS')
        self.assertEqual(set(kinds), set(actions))
        for kind in kinds:
            with self.subTest(kind=kind):
                self.assertIn(actions[kind], ('launch', 'copy', 'open', 'run', 'clipboard', 'none'))

    def test_a_message_row_is_never_activatable(self):
        rows = model('build({mode: "application", argument: "zzz"}, {applications: []})')
        self.assertEqual('message', rows[0]['kind'])
        self.assertIsNone(model('activation(JSON.parse(%s), 0)' % json.dumps(json.dumps(rows))))

    def test_the_row_count_is_capped(self):
        applications = [{'id': f'{index}.desktop', 'name': f'App {index}'} for index in range(80)]
        rows = model('build({mode: "application", argument: ""}, {applications: JSON.parse(%s), limit: 5})'
                     % json.dumps(json.dumps(applications)))
        self.assertEqual(5, len(rows))

    def test_a_row_without_a_name_is_skipped_rather_than_rendered_blank(self):
        rows = model('build({mode: "application", argument: ""}, {applications: [{id: "a"}, {name: "B", id: "b"}]})')
        self.assertEqual(['B'], [row['title'] for row in rows])


class TheLauncherBuildsOffscreen(unittest.TestCase):
    def setUp(self):
        if qml_engine.ENGINE_UNAVAILABLE:
            self.skipTest(qml_engine.ENGINE_UNAVAILABLE)

    def run_harness(self, function: str):
        command = [sys.executable, '-c', qml_engine.DRIVER, str(qml_engine.STUBS),
                   str(qml_engine.HARNESSES / 'LauncherHarness.qml'), function]
        result = subprocess.run(command, capture_output=True, text=True,
                                env=qml_engine.engine_environment(), timeout=180)
        lines = [line for line in result.stdout.splitlines() if line.startswith('{')]
        # A TypeError in a binding would leave the result "ok" while the view is
        # broken, so the console output is part of the assertion.
        for noise in ('TypeError:', 'ReferenceError:', 'is not a function'):
            self.assertNotIn(noise, result.stderr, result.stderr)
        self.assertTrue(lines, result.stdout + result.stderr)
        return json.loads(lines[-1])

    def assert_ok(self, function: str):
        self.assertEqual('ok', self.run_harness(function).get('result'))

    def test_both_variants_build(self):
        self.assert_ok('exercise')

    def test_the_list_is_ranked_in_the_order_the_helper_gave(self):
        self.assert_ok('rankedApplications')

    def test_enter_activates_the_selected_row(self):
        self.assert_ok('enterActivatesSelected')

    def test_a_calculation_is_copied_and_carries_its_answer(self):
        self.assert_ok('calculatorCopies')

    def test_a_failed_calculation_explains_itself(self):
        self.assert_ok('failedCalculationExplains')

    def test_an_empty_list_has_nothing_to_activate(self):
        self.assert_ok('emptyListHasNoActivation')

    def test_selection_never_leaves_the_list(self):
        self.assert_ok('selectionStaysInRange')

    def test_emoji_and_web_rows_carry_copy_and_open(self):
        self.assert_ok('emojiAndWebRows')

    def test_a_system_row_is_run_and_an_empty_verb_is_not(self):
        self.assert_ok('systemRows')


class TheSurfaceStaysPure(unittest.TestCase):
    def test_no_shell_import_no_colour_no_oversize_file(self):
        for path in sorted(LAUNCHER.iterdir()):
            if path.suffix not in ('.qml', '.js'):
                continue
            with self.subTest(path=path.name):
                text = path.read_text(encoding='utf-8')
                self.assertNotIn('import Quickshell', text)
                self.assertNotRegex(text, r'"#[0-9a-fA-F]{3,8}"')
                self.assertLess(len(text.splitlines()), 400)
                self.assertIn('Copyright (C) 2026 Safari', text)

    def test_the_view_does_not_evaluate_or_build_commands(self):
        """Routing lives in Python; a QML file that parsed arithmetic would be a second one."""
        text = (LAUNCHER / 'PureLauncher.qml').read_text(encoding='utf-8')
        self.assertNotIn('eval(', text)
        self.assertNotIn('function calculate', text)


if __name__ == '__main__':
    unittest.main()
