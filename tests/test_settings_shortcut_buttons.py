# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""A button row on the Shortcuts page is wired, and says what the tool said.

Purpose
    `_button_row` used to connect `activated` for exactly one hard-coded row -- the
    welcome tour -- so any other button a page declared was drawn and did nothing. That
    is the worst kind of dead control: it looks pressable, nothing explains the silence,
    and the person concludes the setting is broken rather than unimplemented. This module
    asserts the two things that fix it: every button is connected, and a button whose
    action returns a sentence has that sentence shown instead of dropped.

Inputs
    The real plan for the Shortcuts page, and a mocked toolkit, so this runs with no
    display (which is the whole reason the renderer is separable from the plan).

Outputs
    Assertions.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SETTINGS = ROOT / 'iarch' / 'settings-app'
if str(SETTINGS) not in sys.path:
    sys.path.insert(0, str(SETTINGS))

from iarch_settings import widgets  # noqa: E402
from iarch_settings.pages import plan, shortcuts  # noqa: E402


def button_rows():
    """Every button row on the Shortcuts page, from the built plan."""
    page = shortcuts.build(plan.default_context())
    found = []
    for group in page.groups:
        for row in group.walk() if hasattr(group, 'walk') else group.rows:
            if row.kind == 'button':
                found.append(row)
    return found


class EveryButtonIsWired(unittest.TestCase):
    def test_the_page_declares_buttons_at_all(self):
        self.assertTrue(button_rows(), 'the editing half of the page has no buttons')

    def test_each_one_is_connected_and_never_reads_as_inert(self):
        context = plan.default_context()
        for row in button_rows():
            with self.subTest(row=row.title):
                renderer = widgets.Renderer(context)
                control = mock.MagicMock()
                with mock.patch.object(widgets, 'Adw') as adw, \
                     mock.patch.object(renderer, 'ensure'), \
                     mock.patch.object(renderer, '_labelled'):
                    adw.ButtonRow.return_value = control
                    renderer._button_row(row)
                self.assertTrue(control.connect.called,
                                f'{row.title} is drawn and never connected')
                self.assertEqual('activated', control.connect.call_args.args[0])

    def test_every_button_names_an_action_that_resolves(self):
        context = plan.default_context()
        for row in button_rows():
            with self.subTest(row=row.title):
                self.assertTrue(row.action, f'{row.title} has no action')
                self.assertIsNotNone(context.resolve(row.action),
                                     f'{row.action} does not resolve, so the button is dead')


class TheSentenceTheToolSaidIsShown(unittest.TestCase):
    """A keybind refusal is the reason the page exists; it must reach the person."""

    def test_a_refusal_is_shown_verbatim(self):
        context = plan.default_context()
        row = next(row for row in button_rows() if row.action == 'shortcuts.change_key')
        renderer = widgets.Renderer(context)
        control = mock.MagicMock()
        sentence = ('conflict: applications.file-manager: already bound by '
                    "'applications.terminal' — set: refused; nothing was changed")
        with mock.patch.object(widgets, 'Adw') as adw, \
             mock.patch.object(renderer, 'ensure'), \
             mock.patch.object(renderer, '_labelled'), \
             mock.patch.object(renderer, 'activate', return_value=True), \
             mock.patch.object(renderer, 'call', return_value=sentence):
            adw.ButtonRow.return_value = control
            renderer._button_row(row)
            renderer.answers[id(row)] = sentence
            press = control.connect.call_args.args[1]
            press(control)
        self.assertIn(sentence, renderer.messages,
                      'the tool refused and the page said nothing about it')

    def test_a_button_that_did_nothing_shows_nothing(self):
        context = plan.default_context()
        row = button_rows()[0]
        renderer = widgets.Renderer(context)
        control = mock.MagicMock()
        with mock.patch.object(widgets, 'Adw') as adw, \
             mock.patch.object(renderer, 'ensure'), \
             mock.patch.object(renderer, '_labelled'), \
             mock.patch.object(renderer, 'activate', return_value=False):
            adw.ButtonRow.return_value = control
            before = len(renderer.messages)
            renderer._button_row(row)
            control.connect.call_args.args[1](control)
        self.assertEqual(before, len(renderer.messages),
                         'a press that did nothing invented a message')

    def test_action_exception_is_reported_without_escaping_the_button_callback(self):
        context = plan.default_context()
        row = button_rows()[0]
        renderer = widgets.Renderer(context)
        with self.assertLogs('iarch_settings.widgets', level='ERROR'), \
             mock.patch.object(renderer, 'call', side_effect=RuntimeError('test failure')):
            self.assertFalse(renderer.activate(row))
        self.assertTrue(any('Could not complete' in message and 'test failure' in message
                            for message in renderer.messages))

    def test_reader_exception_becomes_an_unavailable_answer(self):
        context = plan.default_context()
        renderer = widgets.Renderer(context)
        with self.assertLogs('iarch_settings.widgets', level='ERROR'), \
             mock.patch.object(renderer, 'resolve', return_value=lambda: (_ for _ in ()).throw(
                 RuntimeError('reader failed'))):
            self.assertIsNone(renderer.maybe('test.reader'))
        self.assertTrue(any('Could not read test.reader' in message
                            for message in renderer.messages))

    def test_an_action_returning_none_is_not_drawn_as_a_sentence(self):
        context = plan.default_context()
        row = button_rows()[0]
        renderer = widgets.Renderer(context)
        control = mock.MagicMock()
        with mock.patch.object(widgets, 'Adw') as adw, \
             mock.patch.object(renderer, 'ensure'), \
             mock.patch.object(renderer, '_labelled'), \
             mock.patch.object(renderer, 'activate', return_value=True), \
             mock.patch.object(renderer, 'call', return_value=None):
            adw.ButtonRow.return_value = control
            before = len(renderer.messages)
            renderer._button_row(row)
            renderer.answers[id(row)] = None
            control.connect.call_args.args[1](control)
        self.assertEqual(before, len(renderer.messages))


if __name__ == '__main__':  # pragma: no cover
    unittest.main()
