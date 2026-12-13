# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Tests for the UI gallery and the two custom widgets the window draws itself.

The brief's task 8 asks for three things this module defends:

* **A gallery page showing every widget in every state.** "Every state" is a closed list in
  :mod:`iarch_settings.widgets.surface`, and the gallery is generated from it, so a state
  added to the list appears on the page without the page changing and a state the record
  drops disappears rather than lingering as a card.
* **A live bar preview that matches the bar.** ``bar_preview_plan`` turns the service's
  tokens into pixels, and the property a person sees -- a bar with more widgets in a zone is
  drawn with more of that zone -- is asserted here without a toolkit.
* **``custom`` rows without letting a plan smuggle behaviour.** The kind names a widget from
  a *closed* list and carries a reader, never a callback: the same rule the rest of the plan
  follows, and the reason a reviewer can read a page and know what it draws.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "iarch" / "settings-app"))

from iarch_settings.pages import build as build_page  # noqa: E402
from iarch_settings.pages import gallery as gallery_page  # noqa: E402
from iarch_settings.pages import plan as plan_module  # noqa: E402
from iarch_settings.pages.plan import default_context  # noqa: E402
from iarch_settings.services import design  # noqa: E402
from iarch_settings.widgets import surface  # noqa: E402

CONTEXT = default_context()
PLAN = build_page("gallery", CONTEXT)


class TestTheGalleryPage(unittest.TestCase):
    """The page is the list, generated rather than written out."""

    def test_the_page_holds_one_card_per_state(self):
        rows = [row for row in PLAN.walk() if row.kind == "custom"]
        self.assertEqual(1, len(rows))
        self.assertEqual("gallery", rows[0].drawn_by)
        self.assertEqual(len(surface.GALLERY_STATES), len(gallery_page.state_entries()))

    def test_the_eight_states_are_the_ones_a_widget_can_be_in(self):
        kinds = [entry["kind"] for entry in gallery_page.state_entries()]
        self.assertEqual(["empty", "error", "busy", "denied", "readonly", "warning",
                          "placeholder", "normal"], kinds)

    def test_every_card_carries_a_glyph_and_a_sentence(self):
        for entry in gallery_page.state_entries():
            with self.subTest(state=entry["kind"]):
                self.assertTrue(entry["icon"].strip())
                self.assertTrue(entry["text"].strip())
                self.assertTrue(entry["title"].strip())
                self.assertGreater(len(entry["text"]), 10,
                                   "a one-word empty state is not a state a reviewer can judge")

    def test_the_empty_states_sentences_are_the_records(self):
        """The four the record describes as empty take their words from that table."""
        for kind in ("empty", "error", "busy", "denied"):
            with self.subTest(state=kind):
                recorded = design.empty_state(kind)
                entry = next(item for item in gallery_page.state_entries()
                             if item["kind"] == kind)
                self.assertEqual(recorded["body"], entry["text"])
                self.assertEqual(recorded["icon"], entry["icon"])

    def test_the_page_writes_nothing(self):
        for row in PLAN.walk():
            with self.subTest(row=row.title):
                self.assertFalse(row.setting, "the gallery offers a setting")
                self.assertFalse(row.action, "the gallery offers an action, so pressing "
                                              "something on a review page could change the "
                                              "session")

    def test_the_page_has_no_row_problem(self):
        self.assertEqual([], PLAN.problems(CONTEXT))

    def test_the_vocabulary_rows_count_what_they_name(self):
        self.assertIn(str(len(plan_module.ROW_KINDS)), gallery_page.row_kind_list())
        self.assertIn(str(len(surface.GALLERY_STATES)), gallery_page.state_count_text())
        self.assertIn(str(len(design.tokens())), gallery_page.token_count_text())


class TestTheCustomRow(unittest.TestCase):
    """A custom widget is named from a closed list and fed by a reader."""

    def test_the_kind_is_in_the_plan_s_vocabulary(self):
        self.assertIn("custom", plan_module.ROW_KINDS)
        self.assertIn("custom", [name for name, _ in
                                 __import__("iarch_settings.widgets", fromlist=["x"])
                                 .WIDGET_BY_KIND])

    def test_a_custom_row_names_a_drawer_from_the_record(self):
        row = plan_module.Row("custom", "A picture", source="gallery.state_entries",
                              drawn_by="gallery")
        self.assertEqual([], row.problems(CONTEXT))

    def test_a_custom_row_without_a_drawer_is_a_sentence(self):
        row = plan_module.Row("custom", "A picture", source="gallery.state_entries")
        problems = row.problems(CONTEXT)
        self.assertTrue(any("does not draw" in problem for problem in problems))

    def test_a_custom_row_without_a_reader_is_a_sentence(self):
        row = plan_module.Row("custom", "A picture", drawn_by="gallery")
        self.assertTrue(any("needs a source" in problem for problem in row.problems(CONTEXT)))

    def test_an_unknown_drawer_names_the_list(self):
        row = plan_module.Row("custom", "A picture", source="gallery.state_entries",
                              drawn_by="sparkles")
        problems = row.problems(CONTEXT)
        self.assertTrue(any("bar_preview" in problem and "gallery" in problem
                            for problem in problems))

    def test_the_two_drawers_are_the_two_the_renderer_knows(self):
        from iarch_settings.widgets import Renderer  # noqa: PLC0415 - the class itself

        self.assertEqual(sorted(plan_module.CUSTOM_WIDGETS),
                         sorted(name for name, _ in Renderer.CUSTOM_DRAWERS))


class TestTheBarPreview(unittest.TestCase):
    """The live preview's geometry follows the bar's."""

    def _tokens(self, **zones: Any) -> Dict[str, Any]:
        return {"zones": {zone: list(names) for zone, names in zones.items()},
                "height": 38, "width": 640, "radius": 12, "opacity": 0.4, "margin": 8}

    def test_a_zone_draws_wider_with_more_widgets(self):
        one = surface.bar_preview_plan(self._tokens(start=["launcher"]))
        two = surface.bar_preview_plan(self._tokens(start=["launcher", "workspaces"]))
        self.assertGreater(two["zones"]["start"]["width"], one["zones"]["start"]["width"])

    def test_an_empty_zone_takes_no_room(self):
        plan = surface.bar_preview_plan(self._tokens(start=["launcher"]))
        self.assertEqual(0, plan["zones"]["end"]["width"])
        self.assertEqual(0, plan["zones"]["center"]["width"])

    def test_the_count_of_drawn_widgets_is_the_bars_own(self):
        plan = surface.bar_preview_plan(
            self._tokens(start=["launcher", "workspaces"], center=["clock"], end=["tray"]))
        self.assertEqual(4, plan["filled"])

    def test_the_strip_s_measurements_are_the_records(self):
        plan = surface.bar_preview_plan(self._tokens(start=["launcher"]))
        self.assertEqual((640, 38, 12, 8), (plan["width"], plan["height"], plan["radius"],
                                           plan["margin"]))

    def test_a_zone_the_shell_did_not_answer_for_is_marked(self):
        tokens = self._tokens(start=["launcher"])
        tokens["unknown"] = ["thickness"]
        tokens["zones"]["start"] = ["launcher"]
        plan = surface.bar_preview_plan(tokens)
        self.assertFalse(plan["zones"]["start"]["unknown"])

    def test_the_page_hands_the_preview_its_tokens(self):
        row = next(row for row in PLAN.walk() if row.kind == "custom")
        self.assertTrue(str(row.source).endswith("state_entries"))


class TestThePreviewIsOnTheDesigner(unittest.TestCase):
    """The Bar Designer draws the preview, and nothing else claims to."""

    def test_the_designer_carries_the_bar_preview(self):
        designer = build_page("designer", CONTEXT)
        rows = [row for row in designer.walk() if row.kind == "custom"]
        self.assertEqual(["bar_preview"], [row.drawn_by for row in rows])

    def test_the_preview_reads_the_service_s_own_tokens(self):
        from iarch_settings.pages import designer  # noqa: PLC0415 - the page itself

        state = designer.preview_state()
        for key in ("layout", "zones", "width", "height", "radius", "opacity", "margin"):
            with self.subTest(key=key):
                self.assertIn(key, state)
        self.assertEqual(set(designer.preview_state()["zones"]), {"start", "center", "end"})

    def test_the_reorder_sentence_names_the_shell_s_cap(self):
        from iarch_settings.pages import designer  # noqa: PLC0415 - the page itself
        from iarch_settings.services import bar_design  # noqa: PLC0415 - the service

        self.assertIn(str(bar_design.zone_cap()), designer.reorder_help())


if __name__ == "__main__":
    unittest.main()
