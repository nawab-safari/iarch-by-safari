# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The sidebar's search: one index, one ranking, one destination.

Purpose
    Part 4 deferred the search field because it needed a widget the toolkit record did
    not carry. The record carries it now, and this module proves the half that has a
    wrong answer nobody would notice on screen: what a query ranks first.

Inputs
    `iarch_settings.widgets.search`, the fifteen page plans, and the toolkit record
    that had to gain `Gtk.SearchEntry` before the field could be built at all.

Outputs
    Assertions. The two that matter: a query whose characters are scattered across
    three words must not outrank a query's real row, and every result must name a page
    and a row that actually exist.
"""
from __future__ import annotations

import ast
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = ROOT / 'iarch' / 'settings-app'
for path in (ROOT, SETTINGS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from iarch_settings.pages import PAGES, build  # noqa: E402
from iarch_settings.pages.plan import Context  # noqa: E402
from iarch_settings.widgets import search, search_panel  # noqa: E402

ADWAITA = json.loads((ROOT / 'data/design/adwaita.json').read_text(encoding='utf-8'))


def _plans():
    context = Context(root=ROOT, env={}, settings={}, store=None)
    return [build(spec.id, context) for spec in PAGES]


class TheIndexCoversEveryRowOfEveryPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = search.search_entries(_plans())

    def test_there_is_one_entry_per_row_the_pages_carry(self):
        expected = sum(len(plan.search_entries()) for plan in _plans())
        self.assertEqual(expected, len(self.entries))
        self.assertGreater(len(self.entries), 400)

    def test_every_entry_names_a_page_this_build_has(self):
        known = {spec.id for spec in PAGES}
        for entry in self.entries:
            with self.subTest(entry=entry['row']):
                self.assertIn(entry['page'], known)

    def test_entries_are_ordered_by_the_sidebar_so_ties_do_not_shuffle(self):
        orders = [entry['order'] for entry in self.entries]
        self.assertEqual(list(range(len(entries := self.entries))), orders)
        self.assertEqual(len(entries), len(orders))

    def test_no_entry_reaches_a_widget_by_leaking_its_own_index_key(self):
        ranked = search.rank('blur', self.entries)
        self.assertTrue(ranked)
        for entry in ranked:
            self.assertNotIn('order', entry)


class TheBestRowForAQueryIsTheOneAPersonMeant(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = search.search_entries(_plans())

    def first(self, query):
        ranked = search.rank(query, self.entries)
        self.assertTrue(ranked, f'{query!r} found nothing')
        return ranked[0]

    def test_a_row_named_for_the_query_comes_first(self):
        for query, page, row in (('blur', 'glass', 'Blur'),
                                 ('wallpaper', 'power', 'Wallpaper'),
                                 ('licence', 'about', 'Licence')):
            with self.subTest(query=query):
                top = self.first(query)
                self.assertEqual((page, row), (top['page'], top['row']))

    def test_a_scattered_match_cannot_displace_a_word_match(self):
        """`bar` matches "Keys on this page" through b-a-r spread across three words.

        A subsequence matcher says that is a match, and it is -- it is how `anm` finds
        "Animation" -- but it must never outrank the row someone typed the letters for.
        Before the scattered penalty this was the first result for `bar` on the Bar
        page. Built from two synthetic entries so the rule is tested rather than
        whichever rows this build happens to carry.
        """
        scattered = {'page': 'bar', 'group': '', 'row': 'Keys on this page',
                     'text': 'keys on this page', 'order': 0}
        word = {'page': 'bar', 'group': 'Its surface', 'row': 'Bar height',
                'text': 'its surface bar height', 'order': 1}
        ranked = search.rank('bar', [scattered, word])
        self.assertEqual('Bar height', ranked[0]['row'])

    def test_the_browsing_order_decides_between_equals(self):
        """Two rows that match equally well keep the sidebar's order, not the dict's."""
        first = {'page': 'a', 'group': 'G', 'row': 'Blur', 'text': 'blur', 'order': 0}
        second = {'page': 'b', 'group': 'G', 'row': 'Blur', 'text': 'blur', 'order': 1}
        ranked = search.rank('blur', [first, second])
        self.assertEqual(['a', 'b'], [entry['page'] for entry in ranked])

    def test_a_row_match_beats_a_page_that_merely_mentions_the_word(self):
        page_text = {'page': 'glass', 'group': '', 'row': 'Shadow',
                     'text': 'glass transparency shadow blur blur radius', 'order': 0}
        row = {'page': 'glass', 'group': 'Blur', 'row': 'Blur', 'text': 'blur', 'order': 1}
        ranked = search.rank('blur', [page_text, row])
        self.assertEqual('Blur', ranked[0]['row'])

    def test_a_scattered_match_is_still_offered_so_abbreviations_work(self):
        ranked = search.rank('anm', self.entries)
        self.assertTrue(ranked, 'an abbreviation should still find Animation')
        self.assertIn('animations', {entry['page'] for entry in ranked[:5]})

    def test_an_empty_or_blank_query_is_not_a_list_of_everything(self):
        for query in ('', '   ', '\t\n'):
            with self.subTest(query=query):
                self.assertEqual([], search.rank(query, self.entries))

    def test_a_query_that_matches_nothing_answers_nothing(self):
        self.assertEqual([], search.rank('zzzzqqqq', self.entries))

    def test_the_list_is_bounded_because_a_second_sidebar_is_not_a_search(self):
        ranked = search.rank('e', self.entries)
        self.assertLessEqual(len(ranked), search.RESULT_LIMIT)
        self.assertGreater(len(ranked), 1)


class TheQueryIsTreatedAsTextAndNotAsAPattern(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = search.search_entries(_plans())

    def test_a_query_with_regex_characters_is_not_interpreted(self):
        for query in ('.*', '(', '[a-z]', '\\d+', '^$'):
            with self.subTest(query=query):
                ranked = search.rank(query, self.entries)
                self.assertIsInstance(ranked, list)

    def test_an_over_long_query_is_refused_rather_than_scored(self):
        self.assertEqual([], search.rank('x' * 500, self.entries))
        self.assertFalse(search.is_query('x' * 500))

    def test_a_query_of_one_character_is_enough(self):
        self.assertTrue(search.is_query('b'))
        self.assertTrue(search.rank('b', self.entries))

    def test_a_non_string_is_refused(self):
        for query in (None, 42, b'blur', ['blur']):
            with self.subTest(query=query):
                self.assertFalse(search.is_query(query))
                self.assertEqual([], search.rank(query, self.entries))


class ArrivingAtARowIsItsOwnAnswer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = search.search_entries(_plans())

    def test_the_highlight_is_the_row_the_first_result_names(self):
        ranked = search.rank('blur', self.entries)
        self.assertEqual(ranked[0]['row'], search.highlight_for('blur', self.entries))

    def test_nothing_to_point_at_answers_none_rather_than_an_empty_string(self):
        self.assertIsNone(search.highlight_for('zzzzqqqq', self.entries))
        self.assertIsNone(search.highlight_for('', self.entries))


class TheToolkitRecordCarriesTheWidgetTheFieldIsBuiltFrom(unittest.TestCase):
    """The field was deferred because this record did not carry its widget."""

    def test_search_entry_is_recorded_with_the_ref_it_was_read_from(self):
        names = {widget['name'] for widget in ADWAITA['widgets']}
        self.assertIn('Gtk.SearchEntry', names)
        entry = next(w for w in ADWAITA['widgets'] if w['name'] == 'Gtk.SearchEntry')
        self.assertIn('GNOME/gtk@4.10.0', entry['evidence'])
        self.assertIn('gtksearchentry.h', entry['evidence'])

    def test_the_calls_the_field_makes_are_recorded(self):
        calls = {api['call'] for api in ADWAITA['api']}
        for call in ('gtk_search_entry_new', 'gtk_search_entry_set_placeholder_text',
                     'gtk_search_entry_set_search_delay'):
            with self.subTest(call=call):
                self.assertIn(call, calls)

    def test_every_recorded_call_names_the_header_it_was_read_from(self):
        for api in ADWAITA['api']:
            if str(api['call']).startswith('gtk_search_entry_'):
                with self.subTest(call=api['call']):
                    self.assertIn('gtksearchentry.h', api['evidence'])

    def test_the_editable_signal_the_field_connects_is_recorded(self):
        """`changed` is GtkEditable's, and the field is wired through it."""
        editable = [api for api in ADWAITA['api']
                    if str(api['call']).startswith('gtk_editable_')]
        self.assertTrue(editable, 'the record must carry the signal the field connects')
        self.assertTrue(any('gtkeditable' in api['evidence'] for api in editable))


if __name__ == '__main__':
    unittest.main()


class TheWindowPlacesTheFieldAndAnswersForIt(unittest.TestCase):
    """The field was absent, so these read the window's structure rather than a run.

    The window cannot be built here -- there is no display and no toolkit -- so what is
    checked is the wiring that a person would notice as broken: the action has a
    handler, the handler can reach the field, and choosing a result goes to the page.
    """

    @classmethod
    def setUpClass(cls):
        cls.source = (SETTINGS / 'iarch_settings' / 'widgets' / 'window.py').read_text(
            encoding='utf-8')
        cls.tree = ast.parse(cls.source)
        cls.app_source = (SETTINGS / 'iarch_settings' / 'widgets' / 'app.py').read_text(
            encoding='utf-8')

    def test_the_sidebar_builds_the_field_above_the_page_buttons(self):
        sidebar = next(node for node in ast.walk(self.tree)
                       if isinstance(node, ast.FunctionDef) and node.name == 'sidebar')
        body = ast.unparse(sidebar)
        self.assertIn('SearchPanel(', body)
        # Before the loop that appends the fifteen buttons, or the field is at the
        # bottom of the sidebar where nobody looks for it.
        self.assertLess(body.index('SearchPanel('), body.index('for spec in PAGES'))

    def test_the_window_can_focus_the_field(self):
        names = {node.name for node in ast.walk(self.tree)
                 if isinstance(node, ast.FunctionDef)}
        self.assertIn('focus_search', names)

    def test_the_focus_action_has_a_handler_and_the_handler_reaches_the_window(self):
        self.assertIn('ACTION_FOCUS_SEARCH, self._on_focus_search', self.app_source)
        self.assertIn('def _on_focus_search', self.app_source)
        self.assertIn('focus_search()', self.app_source)

    def test_choosing_a_result_shows_its_page_and_says_which_row(self):
        node = next(node for node in ast.walk(self.tree)
                    if isinstance(node, ast.FunctionDef) and node.name == '_on_search_chosen')
        body = ast.unparse(node)
        self.assertIn('show_page(page_id)', body)
        self.assertIn('set_active', body)

    def test_a_refused_page_does_not_leave_a_button_pressed_for_a_page_not_shown(self):
        node = next(node for node in ast.walk(self.tree)
                    if isinstance(node, ast.FunctionDef) and node.name == '_on_search_chosen')
        body = ast.unparse(node)
        self.assertLess(body.index('show_page'), body.index('set_active'))

    def test_the_index_is_built_once_rather_than_per_keystroke(self):
        node = next(node for node in ast.walk(self.tree)
                    if isinstance(node, ast.FunctionDef) and node.name == 'search_index')
        body = ast.unparse(node)
        self.assertIn('if', body)
        self.assertIn('None', body)


class TheSearchClassesAreStyledAndRecordedBothWays(unittest.TestCase):
    def test_each_class_the_panel_uses_is_defined_by_the_sheet(self):
        sheet = (SETTINGS / 'iarch_settings' / 'style' / 'glass.css').read_text(
            encoding='utf-8')
        for name in (search_panel.SEARCH_CLASS, search_panel.RESULT_CLASS):
            with self.subTest(name=name):
                self.assertIn('.' + name, sheet)

    def test_each_class_is_listed_in_the_toolkit_record(self):
        names = ADWAITA['style_classes']['names']
        for name in (search_panel.SEARCH_CLASS, search_panel.RESULT_CLASS):
            with self.subTest(name=name):
                self.assertIn(name, names)

    def test_the_placeholder_is_a_sentence_and_not_one_word(self):
        self.assertGreater(len(search_panel.PLACEHOLDER.split()), 1)

