# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The notification centre's arithmetic, and the surface that draws it.

Purpose
    Part 3's OSD established the pattern and Part 5 needs it again: everything with a
    wrong answer that looks like nothing on screen goes into a tested .js file, and the
    QML becomes a drawing of the answers. A card that vanishes one frame before the next
    slides up is a flicker nobody files; a countdown restarted by an unrelated arrival
    makes an old card look new; a dismiss that removes the wrong card deletes one nobody
    read.

Inputs
    `iarch/shell/surfaces/notifications/notification_centre.js` through Node, and the
    surface itself through `NotificationCentreHarness.qml` against a fake adapter.

Outputs
    Assertions. The two worth keeping are that a hovered card is never withdrawn -- the
    spec's pause promise, honoured in the rule rather than in a timer nobody can see --
    and that `expireTimeout: -1` means *never* while `expireTimeout: 0` means *the
    server did not say*, because collapsing those two loses every notification an
    application deliberately holds open.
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

SURFACE = ROOT / 'iarch' / 'shell' / 'surfaces' / 'notifications' / 'notification_centre.js'
SURFACE_QML = SURFACE.parent / 'PureNotificationCentre.qml'
HARNESS = ROOT / 'tests' / 'qml' / 'NotificationCentreHarness.qml'

NODE = shutil.which('node')
PREFIX = 'var n = require(process.argv[1]);'


def run(script: str):
    """Evaluate one snippet against the module and answer what it printed as JSON."""
    if NODE is None:
        raise unittest.SkipTest('node is not installed, so the JavaScript cannot run')
    result = subprocess.run([NODE, '-e', PREFIX + script, str(SURFACE)],
                            capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise AssertionError(result.stderr.strip() or 'node failed')
    return json.loads(result.stdout)


class TheLifetimeOfOneNotification(unittest.TestCase):
    def test_a_notification_that_states_no_timeout_gets_the_shells_default(self):
        self.assertEqual(6000, run('console.log(JSON.stringify(n.lifetime({}, 6000)))'))
        self.assertEqual(9000, run('console.log(JSON.stringify(n.lifetime({expireTimeout: 0}, 9000)))'))

    def test_a_stated_timeout_is_honoured(self):
        self.assertEqual(3000, run('console.log(JSON.stringify(n.lifetime({expireTimeout: 3000}, 6000)))'))

    def test_negative_one_means_never_and_is_not_the_same_as_zero(self):
        """The distinction that loses notifications when it is collapsed."""
        never = run('console.log(JSON.stringify(n.lifetime({expireTimeout: -1}, 6000)))')
        unset = run('console.log(JSON.stringify(n.lifetime({expireTimeout: 0}, 6000)))')
        self.assertEqual(0, never, 'a server that said never must not get a timeout')
        self.assertEqual(6000, unset, 'a server that said nothing gets ours')
        self.assertNotEqual(never, unset)

    def test_an_urgent_notification_stays_until_it_is_dealt_with(self):
        self.assertEqual(0, run('console.log(JSON.stringify(n.lifetime({urgency: 2}, 6000)))'))

    def test_a_timeout_that_is_not_a_number_falls_back_rather_than_exploding(self):
        for value in ('"soon"', 'null', 'NaN', '{}', '[]'):
            with self.subTest(expireTimeout=value):
                answer = run(f'console.log(JSON.stringify(n.lifetime({{expireTimeout: {value}}}, 6000)))')
                self.assertEqual(6000, answer)

    def test_an_absurd_timeout_is_capped_at_a_day(self):
        self.assertEqual(86400000, run('console.log(JSON.stringify(n.lifetime({expireTimeout: 1e12}, 6000)))'))


class UrgencyHasThreeValues(unittest.TestCase):
    def test_the_three_bands_and_their_boundaries(self):
        cases = {'0': 0, '1': 1, '2': 2, '3': 2, '-1': 0, '"2"': 2}
        for value, expected in cases.items():
            with self.subTest(urgency=value):
                self.assertEqual(expected, run(f'console.log(JSON.stringify(n.urgency({{urgency: {value}}})))'))

    def test_a_missing_or_broken_urgency_is_normal_and_never_critical(self):
        for value in ('undefined', 'null', '"urgent"', '{}'):
            with self.subTest(urgency=value):
                self.assertEqual(1, run(f'console.log(JSON.stringify(n.urgency({{urgency: {value}}})))'))
        self.assertEqual(1, run('console.log(JSON.stringify(n.urgency(null)))'))


class WhatIsDrawnNewestFirstAndBounded(unittest.TestCase):
    def test_newest_first(self):
        answer = run('''
            var recs = [{id: 1, timestamp: 100}, {id: 2, timestamp: 300}, {id: 3, timestamp: 200}];
            console.log(JSON.stringify(n.visible(recs, 5).map(function (r) { return r.id })));
        ''')
        self.assertEqual([2, 3, 1], answer)

    def test_at_most_the_limit_and_it_keeps_the_newest(self):
        answer = run('''
            var recs = [];
            for (var i = 0; i < 20; i++) recs.push({id: i, timestamp: i});
            console.log(JSON.stringify(n.visible(recs, 3).map(function (r) { return r.id })));
        ''')
        self.assertEqual([19, 18, 17], answer)

    def test_records_sharing_a_timestamp_keep_their_arrival_order(self):
        """A burst from one application shares a second, so time alone cannot sort it."""
        answer = run('''
            var recs = [{id: "a", timestamp: 500}, {id: "b", timestamp: 500}, {id: "c", timestamp: 500}];
            console.log(JSON.stringify(n.visible(recs, 5).map(function (r) { return r.id })));
        ''')
        self.assertEqual(['c', 'b', 'a'], answer)

    def test_a_seen_notification_is_not_drawn_again(self):
        answer = run('''
            var recs = [{id: 1, timestamp: 1}, {id: 2, timestamp: 2, seen: true}];
            console.log(JSON.stringify(n.visible(recs, 5).map(function (r) { return r.id })));
        ''')
        self.assertEqual([1], answer)

    def test_rubbish_is_not_a_crash(self):
        for value in ('null', 'undefined', '"x"', '42', '{}', '[null, null]'):
            with self.subTest(records=value):
                answer = run(f'console.log(JSON.stringify(n.visible({value}, 5)))')
                self.assertIn(answer, ([], [None, None]))


class WhichCardsHaveRunOutOfTime(unittest.TestCase):
    def test_a_card_with_no_time_expires_after_the_shells_default(self):
        answer = run('''
            var recs = [{id: "x", timestamp: 1000}];
            console.log(JSON.stringify({
                just_before: n.expired(recs, 6999, null, 6000),
                at_the_boundary: n.expired(recs, 7000, null, 6000)
            }));
        ''')
        self.assertEqual([], answer['just_before'])
        self.assertEqual(['x'], answer['at_the_boundary'])

    def test_a_hovered_card_is_never_withdrawn(self):
        """The spec's hover-pause, honoured in the rule rather than in an unseen timer."""
        answer = run('''
            var recs = [{id: "held", timestamp: 1000}, {id: "loose", timestamp: 1000}];
            console.log(JSON.stringify(n.expired(recs, 99999, "held", 6000)));
        ''')
        self.assertEqual(['loose'], answer)

    def test_an_urgent_card_never_expires_however_long_the_clock_runs(self):
        answer = run('''
            console.log(JSON.stringify(n.expired([{id: "u", timestamp: 1, urgency: 2}], 1e9, null, 6000)));
        ''')
        self.assertEqual([], answer)

    def test_a_card_with_no_timestamp_is_left_alone_rather_than_expired_at_once(self):
        """Zero would mean 'born at the epoch', which is every card expiring on arrival."""
        answer = run('''
            console.log(JSON.stringify(n.expired([{id: "a"}, {id: "b", timestamp: 0}], 1e9, null, 6000)));
        ''')
        self.assertEqual([], answer)


class WhatADismissLeavesBehind(unittest.TestCase):
    def test_the_others_keep_their_order_and_the_index_is_reported(self):
        answer = run('''
            var recs = [{id: "a"}, {id: "b"}, {id: "c"}];
            var result = n.afterDismiss(recs, "b");
            console.log(JSON.stringify({
                left: result.remaining.map(function (r) { return r.id }),
                at: result.removedIndex
            }));
        ''')
        self.assertEqual(['a', 'c'], answer['left'])
        self.assertEqual(1, answer['at'])

    def test_dismissing_something_that_is_not_there_removes_nothing(self):
        """A double press, or a card the adapter already withdrew."""
        answer = run('''
            var recs = [{id: "a"}, {id: "b"}];
            var result = n.afterDismiss(recs, "zzz");
            console.log(JSON.stringify({
                count: result.remaining.length, at: result.removedIndex
            }));
        ''')
        self.assertEqual(2, answer['count'])
        self.assertEqual(-1, answer['at'])

    def test_the_id_is_compared_as_text_because_one_source_sends_numbers(self):
        answer = run('''
            var recs = [{id: 7}, {id: 8}];
            console.log(JSON.stringify(n.afterDismiss(recs, "7").remaining.map(function (r) { return r.id })));
        ''')
        self.assertEqual([8], answer)


class HistoryAndTheBadge(unittest.TestCase):
    def test_history_is_newest_first_and_bounded(self):
        answer = run('''
            var recs = [];
            for (var i = 0; i < 200; i++) recs.push({id: i});
            console.log(JSON.stringify(n.history(recs, 5).map(function (r) { return r.id })));
        ''')
        self.assertEqual([199, 198, 197, 196, 195], answer)

    def test_a_notification_updated_in_place_is_one_entry_not_several(self):
        """A download's progress sends the same id again; history is not a log of it."""
        answer = run('''
            var recs = [{id: 1, body: "10%"}, {id: 1, body: "55%"}, {id: 1, body: "done"}];
            var past = n.history(recs, 10);
            console.log(JSON.stringify({count: past.length, body: past[0].body}));
        ''')
        self.assertEqual(1, answer['count'])
        self.assertEqual('done', answer['body'])

    def test_the_badge_counts_only_what_has_not_been_seen(self):
        answer = run('''
            var recs = [{id: 1}, {id: 2, seen: true}, {id: 3}, null];
            console.log(JSON.stringify(n.unreadCount(recs)));
        ''')
        self.assertEqual(2, answer)

    def test_grouping_puts_the_app_with_the_newest_notification_first(self):
        answer = run('''
            var recs = [
                {id: 1, appName: "Quiet", timestamp: 100},
                {id: 2, appName: "Noisy", timestamp: 200},
                {id: 3, appName: "Noisy", timestamp: 300}
            ];
            console.log(JSON.stringify(n.groups(recs).map(function (g) {
                return [g.app, g.records.length]
            })));
        ''')
        self.assertEqual([['Noisy', 2], ['Quiet', 1]], answer)


class TheTextACardDrawsIsText(unittest.TestCase):
    def test_an_unnamed_notification_is_labelled_rather_than_left_blank(self):
        self.assertEqual('Notification', run('console.log(JSON.stringify(n.appLabel({})))'))
        self.assertEqual('Notification', run('console.log(JSON.stringify(n.appLabel(null)))'))

    def test_control_characters_are_removed_and_newlines_are_kept(self):
        answer = run('''
            console.log(JSON.stringify(n.bodyText({body: "one\\ntwo\\u0007three"}, 100)));
        ''')
        self.assertEqual('one\ntwo three', answer)

    def test_a_very_long_body_is_capped(self):
        answer = run('console.log(JSON.stringify(n.bodyText({body: "x".repeat(5000)}, 100).length))')
        self.assertEqual(100, answer)


class TheSurfaceAsksAndNeverActs(unittest.TestCase):
    """Built offscreen in a real QML engine, against a fake adapter."""

    def run_harness(self, function: str):
        # engine_environment() is the one place that knows about the sandbox's Qt
        # prefix and its loader shim. Repeating that logic here would be a second
        # answer to the same question, and the first version of this method got it
        # wrong: the subprocess could not import PySide6 at all.
        from tests.test_shell_qml_engine import DRIVER, engine_environment
        # No arguments after the function name: the driver forwards sys.argv[4:] to it,
        # and every function here reads its own fixture rather than a parameter. The
        # first version passed a bundle path and an empty JSON array, and the engine
        # answered "buildsEmpty() only accepts 0 argument(s), 2 given".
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

    def test_an_empty_centre_reports_itself_empty(self):
        self.run_harness('buildsEmpty')

    def test_cards_are_drawn_newest_first_and_bounded(self):
        self.run_harness('newestFirstAndBounded')

    def test_the_surface_names_what_expired_and_withdraws_nothing_itself(self):
        self.run_harness('expiredIsAskedNotDone')

    def test_a_hovered_card_is_not_named_however_long_it_has_been_up(self):
        self.run_harness('hoverPausesOneCard')

    def test_an_urgent_card_survives_the_clock(self):
        self.run_harness('urgentOutlivesTheClock')

    def test_a_dismiss_reports_exactly_one_id(self):
        self.run_harness('dismissReportsOneId')

    def test_history_and_grouping_both_render(self):
        self.run_harness('historyAndGrouping')

    def test_a_record_with_no_fields_is_a_card_and_not_the_word_undefined(self):
        self.run_harness('nullRecordsDoNotRenderAsUndefined')


class TheSurfaceImportsNoQuickshell(unittest.TestCase):
    def test_the_pure_surface_is_pure(self):
        text = SURFACE_QML.read_text(encoding='utf-8')
        for forbidden in ('import Quickshell', 'Quickshell.Io', 'WlrLayershell'):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)

    def test_the_rule_module_names_no_command(self):
        text = SURFACE.read_text(encoding='utf-8')
        for forbidden in ('noctalia', 'notify-send', 'systemctl', 'exec', 'spawn'):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)

    def test_the_surface_carries_a_header_and_a_live_status(self):
        text = SURFACE_QML.read_text(encoding='utf-8')
        self.assertIn('Copyright (C) 2026 Safari', text)
        self.assertIn('GPL-3.0-or-later', text)
        self.assertIn('UNTESTED-LIVE', text)


if __name__ == '__main__':
    unittest.main()
