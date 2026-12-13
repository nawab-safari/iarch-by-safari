# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Tests for the motion arithmetic: the five motions, the guard, and reduce-motion.

Every number these tests assert is a field of ``data/design/ui-tokens.json``, and every
property they check is one a person would notice:

* **A curve starts at nothing, ends at everything, and never overshoots.** A cubic Bézier
  with control points inside the unit square cannot leave [0, 1], and this proves the
  implementation agrees rather than trusting the algebra.
* **A spring arrives.** The last frame is exactly the target -- a toggle that stops one
  pixel short of its own state is a toggle that looks broken for the rest of the session.
* **A roll-up keeps the precision of its ends.** A percentage does not roll through 48.4%.
* **A stagger is truncated by the record's own guard.** Forty rows get no wave at all.
* **Reduce motion means zero, not "a very short animation".** The record's own reduce-motion
  block sets every duration to 0, and the service answers the same question a widget asks.
* **Hover lift is a rise.** It is the two elevations' offset, not their blur: a shadow that
  blurs further without moving down is softer, not higher.
* **The indicator is placed from measured geometry.** A stripe inset by a quarter of the row
  is a marker inside the row rather than a divider between two of them.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "iarch" / "settings-app"))

from iarch_settings.pages.plan import default_context  # noqa: E402
from iarch_settings.services import design, motion  # noqa: E402
from iarch_settings.widgets import window as window_module  # noqa: E402

TOKENS: Dict[str, Any] = json.loads(
    (ROOT / "data" / "design" / "ui-tokens.json").read_text(encoding="utf-8"))
SESSION_TOKENS: Dict[str, Any] = json.loads(
    (ROOT / "data" / "design" / "tokens.json").read_text(encoding="utf-8"))
CONTEXT = default_context()


class TestTheCurves(unittest.TestCase):
    """A sampled ease is monotone, bounded, and exact at both ends."""

    def test_every_easing_role_is_a_recorded_name(self):
        """The record names four roles and the service answers every one of them.

        The record's names are ``standard``, ``enter``, ``exit`` and ``emphasized``; the
        curves are named after what they do to the movement (``decelerate``,
        ``accelerate``), and the sheet names the curve by its control points. The join is
        asserted below, role by role, so the two vocabularies cannot drift.
        """
        expected = {"standard": "standard", "enter": "decelerate",
                    "exit": "accelerate", "emphasized": "emphasized"}
        self.assertEqual(sorted(TOKENS["motion"]["easings"]), sorted(expected))
        for role, curve_name in expected.items():
            with self.subTest(role=role):
                self.assertEqual(TOKENS["motion"]["easings"][role], curve_name)
                self.assertIn(curve_name, motion.CURVES)

    def test_every_curve_starts_at_nothing_and_ends_at_everything(self):
        for role in motion.CURVES:
            with self.subTest(role=role):
                self.assertAlmostEqual(0.0, motion.curve(role, 0.0), places=4)
                self.assertAlmostEqual(1.0, motion.curve(role, 1.0), places=4)

    def test_no_curve_leaves_the_unit_square(self):
        for role in motion.CURVES:
            for value in motion.ease(role, 20):
                with self.subTest(role=role):
                    self.assertGreaterEqual(value, -0.001)
                    self.assertLessEqual(value, 1.001)

    def test_every_curve_is_monotone(self):
        for role in motion.CURVES:
            values = motion.ease(role, 20)
            with self.subTest(role=role):
                self.assertEqual(sorted(values), values,
                                 f"{role} goes backwards, which reads as a stutter")

    def test_an_unknown_easing_is_a_sentence(self):
        with self.assertRaises(motion.MotionError):
            motion.curve("bouncy", 0.5)

    def test_the_emphasized_curve_is_the_page_transition_s(self):
        """The sheet writes the same four numbers this module does."""
        sheet = (ROOT / "iarch" / "settings-app" / "iarch_settings" / "style"
                 / "glass.css").read_text(encoding="utf-8")
        x1, y1, x2, y2 = motion.curve_points("emphasized")
        written = f"cubic-bezier({x1:g}, {y1:g}, {x2:g}, {y2:g})"
        self.assertIn(written, sheet.replace("0.0", "0"),
                      "the stylesheet and the motion service disagree about the curve")


class TestTheSpring(unittest.TestCase):
    """A toggle settles, and it settles on its target."""

    def test_the_last_frame_is_exactly_the_target(self):
        for start, end in ((0.0, 1.0), (1.0, 0.0), (0.2, 0.9)):
            with self.subTest(start=start, end=end):
                frames = motion.spring(start, end)
                self.assertEqual(float(end), frames[-1])

    def test_a_spring_overshoots_a_little_and_then_settles(self):
        frames = motion.spring(0.0, 1.0)
        self.assertGreater(max(frames), 1.0, "a spring with no overshoot is a linear slide")
        self.assertGreater(len(frames), 2)

    def test_a_spring_starts_where_it_was(self):
        frames = motion.spring(0.0, 1.0, steps=4)
        self.assertGreater(frames[0], 0.0)
        self.assertLess(frames[0], 0.5)


class TestTheRollUp(unittest.TestCase):
    """A number rolls, and it does not invent precision."""

    def test_a_whole_number_rolls_in_whole_numbers(self):
        frames = motion.roll_up(10, 20, steps=4)
        self.assertEqual(["10", "12", "15", "18", "20"], frames)

    def test_a_fractional_number_keeps_one_decimal(self):
        frames = motion.roll_up(0.0, 1.0, steps=4)
        self.assertEqual(["0.0", "0.2", "0.5", "0.8", "1.0"], frames)

    def test_the_last_frame_is_the_target_the_machine_reported(self):
        self.assertEqual("48", motion.roll_up(0, 48, steps=6)[-1])
        self.assertEqual("48.5", motion.roll_up(0.0, 48.5, steps=6)[-1])

    def test_a_roll_up_that_does_not_move_is_one_frame(self):
        self.assertEqual(["7", "7"], motion.roll_up(7, 7, steps=1))


class TestTheStagger(unittest.TestCase):
    """The delay each row enters at, truncated by the record's own guard."""

    def test_the_step_is_the_records(self):
        self.assertEqual(24, TOKENS["motion"]["stagger_ms"])
        self.assertEqual([0, 24, 48], motion.stagger(3))

    def test_a_long_list_gets_no_stagger_at_all(self):
        guard = TOKENS["motion"]["guard"]
        self.assertEqual([0] * (guard["skip_above"] + 1),
                         motion.stagger(guard["skip_above"] + 1))

    def test_the_guard_is_the_records(self):
        self.assertEqual(TOKENS["motion"]["guard"], design.token("motion.guard"))


class TestTheBudget(unittest.TestCase):
    """More than the record allows at once is drawn finished, not queued."""

    def test_every_request_is_allowed_under_the_limit(self):
        limit = TOKENS["motion"]["guard"]["max_concurrent"]
        self.assertEqual((4, 0), motion.budget(4))

    def test_the_extra_requests_are_skipped_rather_than_queued(self):
        limit = TOKENS["motion"]["guard"]["max_concurrent"]
        allowed, skipped = motion.budget(limit + 6)
        self.assertEqual((limit, 6), (allowed, skipped))

    def test_a_negative_request_is_no_request(self):
        self.assertEqual((0, 0), motion.budget(-3))


class TestReduceMotion(unittest.TestCase):
    """Zero, not "a very short animation"."""

    def test_the_record_sets_every_reduced_duration_to_zero(self):
        for role, value in TOKENS["motion"]["reduce_motion"]["durations"].items():
            with self.subTest(role=role):
                self.assertEqual(0, value)

    def test_the_service_answers_the_same_question_a_widget_asks(self):
        self.assertTrue(motion.should_animate(CONTEXT))
        reduced = design.token("motion.reduce_motion.durations.page")
        self.assertEqual(0, reduced)

    def test_a_zero_duration_transition_is_a_single_finished_frame(self):
        self.assertEqual([(0, 1.0)], motion.frame_plan("page", steps=8, ms=0))

    def test_a_duration_transition_ends_at_its_full_duration(self):
        plan = motion.frame_plan("page", steps=4)
        self.assertEqual(0, plan[0][0])
        self.assertEqual(motion.durations()["page"], plan[-1][0])
        self.assertAlmostEqual(1.0, plan[-1][1], places=4)


class TestTheDurations(unittest.TestCase):
    """Every role resolves to milliseconds, whichever shape the record holds."""

    def test_every_role_resolves_to_a_number(self):
        found = motion.durations()
        self.assertEqual(set(TOKENS["motion"]["durations"]), set(found))
        for role, value in found.items():
            with self.subTest(role=role):
                self.assertIsInstance(value, int)
                self.assertGreaterEqual(value, 0)

    def test_the_named_roles_resolve_through_the_session_tokens(self):
        found = motion.durations()
        session = SESSION_TOKENS["motion"]
        self.assertEqual(session["fast_ms"], found["hover"])
        self.assertEqual(session["normal_ms"], found["toggle"])
        self.assertEqual(session["slow_ms"], found["number"])

    def test_the_page_transition_is_the_number_the_sheet_uses(self):
        sheet = (ROOT / "iarch" / "settings-app" / "iarch_settings" / "style"
                 / "glass.css").read_text(encoding="utf-8")
        self.assertIn(f"transition-duration: {motion.durations()['page']}ms", sheet)


class TestTheHoverLift(unittest.TestCase):
    """A rise, from the two elevations' offsets."""

    def test_the_lift_is_the_offset_difference(self):
        shadows = TOKENS["shadows"]
        expected = abs(int(shadows["e2"]["offset_y"]) - int(shadows["e1"]["offset_y"]))
        self.assertEqual(expected, motion.hover_lift("e1"))
        self.assertEqual(expected, motion.hover_lift("e2"))

    def test_the_lift_is_positive_so_a_card_visibly_rises(self):
        self.assertGreater(motion.hover_lift("e1"), 0)


class TestTheIndicator(unittest.TestCase):
    """A stripe inside the selected row, from that row's own geometry."""

    def test_the_stripe_is_inset_by_a_quarter_of_the_row(self):
        top, height = motion.indicator_offset([(0.0, 40.0), (40.0, 40.0)], 1)
        self.assertEqual((50.0, 20.0), (top, height))

    def test_an_empty_sidebar_answers_nothing_rather_than_guessing(self):
        self.assertEqual((0.0, 0.0), motion.indicator_offset([], 0))

    def test_an_index_past_the_end_answers_nothing(self):
        self.assertEqual((0.0, 0.0), motion.indicator_offset([(0.0, 40.0)], 4))

    def test_the_class_the_indicator_wears_is_the_sheets(self):
        self.assertEqual("iarch-indicator", window_module.NAV_INDICATOR_CLASS)
        sheet = (ROOT / "iarch" / "settings-app" / "iarch_settings" / "style"
                 / "glass.css").read_text(encoding="utf-8")
        self.assertIn(f".{window_module.NAV_INDICATOR_CLASS} {{", sheet)

    def test_the_indicator_is_drawn_once_and_moved_rather_than_drawn_per_row(self):
        source = (ROOT / "iarch" / "settings-app" / "iarch_settings" / "widgets"
                  / "window.py").read_text(encoding="utf-8")
        self.assertIn("def place_indicator", source)
        self.assertLessEqual(source.count("NAV_INDICATOR_CLASS"), 3,
                             "the indicator class is applied in more than one place, so a "
                             "second stripe could be drawn")


class TestTheGuardIsInTheRecord(unittest.TestCase):
    """A budget nobody can read is a budget nobody can tighten."""

    def test_the_guard_has_a_role_and_a_sentence(self):
        guard = TOKENS["motion"]["guard"]
        self.assertTrue(guard["role"].strip())
        self.assertTrue(guard["_note"].strip())

    def test_the_frame_interval_is_about_sixty_frames(self):
        self.assertLessEqual(TOKENS["motion"]["guard"]["frame_ms"], 33)
        self.assertGreaterEqual(TOKENS["motion"]["guard"]["frame_ms"], 8)

    def test_the_skip_threshold_is_above_the_concurrency_limit(self):
        guard = TOKENS["motion"]["guard"]
        self.assertGreater(guard["skip_above"], guard["max_concurrent"],
                           "a list is skipped before it is throttled, which is the wrong "
                           "order: throttle first, skip only the long waves")


if __name__ == "__main__":
    unittest.main()


class TestTheWindowMotionIsVisible(unittest.TestCase):
    """The five motions are named on the Animations page, with the record's own numbers."""

    def setUp(self) -> None:
        from iarch_settings.pages import animations  # noqa: PLC0415 - the page itself

        self.page = animations
        self.plan = animations.build(CONTEXT)

    def test_the_group_is_titled_for_what_it_is(self):
        titles = [group.title for group in self.plan.groups]
        self.assertIn("The window's own motion", titles)
        self.assertNotEqual(titles.index("The window's own motion"),
                            titles.index("Motion"),
                            "the window's motion and the desktop's share a group, so a reader "
                            "cannot tell which numbers are the compositor's")

    def test_each_of_the_five_motions_is_a_row(self):
        titles = [row.title for row in self.page.window_motion_rows()]
        for expected in ("Sidebar indicator", "Page transition", "Toggle spring",
                         "Number roll-up", "Hover lift"):
            with self.subTest(motion=expected):
                self.assertIn(expected, titles)

    def test_every_row_answers_a_sentence_with_a_number_in_it(self):
        """Each reader is called directly: the stub context answers ``None`` for any key."""
        readers = ("indicator_text", "page_text", "spring_text", "roll_text", "lift_text",
                   "guard_text", "reduced_text")
        self.assertEqual([row.source.split(".", 1)[1] for row in self.page.window_motion_rows()],
                         list(readers))
        for name in readers:
            with self.subTest(reader=name):
                text = str(getattr(self.page, name)())
                self.assertTrue(text.strip())
                self.assertTrue(any(character.isdigit() for character in text),
                                "a motion row without a number is a promise, not a setting")

    def test_the_reduced_sentence_says_which_way_the_switch_is(self):
        text = self.page.reduced_text()
        self.assertTrue(text.startswith("on") or text.startswith("off"))

    def test_the_page_has_no_row_problem(self):
        self.assertEqual([], self.plan.problems(CONTEXT))
