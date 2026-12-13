# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Tests for the redesigned window's decisions, without a toolkit.

Part UI's task 3 is a *look*: a floating sidebar, a large header, section cards, icon
badges, tiles, a status strip, empty states, a 200 ms page transition and two density
modes. Almost none of that can be asserted on a machine with no display, so the module
that draws it (:mod:`iarch_settings.widgets.surface`) is split deliberately: every
decision is a function that answers a string, a tuple or a number, and the GTK
construction is a thin method over those answers. This file tests the answers.

What is proven here:

* **The numbers are the record's.** A badge is 32 px because
  ``ui-tokens.json:icon.badge.size`` says 32, and the surface answers 32 by reading it --
  not because a constant in a Python file happens to agree today. The same for the row
  height, the sidebar width, the transition duration and every style class.
* **A badge's gradient is the category's.** A ``warm`` badge gets the record's warm stops,
  an unknown category gets the accent instead of an exception, and a ``neutral`` badge
  carries no provider at all because the sheet already draws it.
* **The four layouts are the record's, both ways.** Every layout a plan may name is a
  layout ``ui-tokens.json:groups`` carries, and every layout the record carries can be
  named -- so a plan cannot ask for a fifth shape and the record cannot hold a dead one.
* **A status strip drops what the machine did not answer.** A pill with ``None`` is not an
  empty pill: the strip reports what it was told, and a gap in it reads as a layout fault.
* **The four empty states say what went wrong.** Each kind has a sentence and a glyph, the
  glyph is in the icon allowlist, and a kind the record does not list is refused.
* **Reduced motion is honoured before the class is added.** The rule cannot live in the
  stylesheet, because the sheet cannot stop a class being added: the window's own
  ``reduced_motion`` is what decides, and this file asserts both the reader and the rule.
* **Home's three new shapes are rows.** The hero's facts are state rows, each tile is a
  button row, the strip's pills are the readers the page already had -- nothing is a
  second kind of control, and every action a tile names is an action a row names.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "iarch" / "settings-app"))

from iarch_settings.pages import build as build_page  # noqa: E402
from iarch_settings.pages import home  # noqa: E402
from iarch_settings.pages import PAGES  # noqa: E402
from iarch_settings.pages.plan import GROUP_LAYOUTS, default_context  # noqa: E402
from iarch_settings.services import design  # noqa: E402
from iarch_settings.widgets import surface  # noqa: E402
from iarch_settings.widgets import window as window_module  # noqa: E402

TOKENS: Dict[str, Any] = json.loads(
    (ROOT / "data" / "design" / "ui-tokens.json").read_text(encoding="utf-8"))
ADWAITA: Dict[str, Any] = json.loads(
    (ROOT / "data" / "design" / "adwaita.json").read_text(encoding="utf-8"))
ICONS: Dict[str, Any] = json.loads(
    (ROOT / "data" / "design" / "ui-icons.json").read_text(encoding="utf-8"))
CLASSES = set(ADWAITA["style_classes"]["names"])
CONTEXT = default_context()
HOME = build_page("home", CONTEXT)


class TestTheNumbersAreTheRecords(unittest.TestCase):
    """A pixel in the interface is a number in the token record."""

    def test_the_badge_size_is_the_records(self):
        self.assertEqual(TOKENS["icon"]["badge"]["size"], design.badge_size())

    def test_the_badge_shrinks_in_compact_density(self):
        compact = design.badge_size(density_mode="compact")
        self.assertLess(compact, design.badge_size())
        self.assertEqual(TOKENS["density"]["modes"]["compact"]["icon_badge"], compact)

    def test_the_row_height_is_the_records(self):
        self.assertEqual(TOKENS["density"]["modes"]["comfortable"]["row_min_height"],
                         design.row_height("comfortable"))
        self.assertEqual(TOKENS["density"]["modes"]["compact"]["row_min_height"],
                         design.row_height("compact"))

    def test_every_measurement_is_a_grid_multiple(self):
        for mode, values in TOKENS["density"]["modes"].items():
            for key in ("row_min_height", "row_padding_x", "card_padding", "icon_badge"):
                with self.subTest(mode=mode, key=key):
                    self.assertEqual(0, values[key] % 4,
                                     f"{mode}.{key} is {values[key]}, which is off the 4px grid")

    def test_the_sidebar_width_comes_from_the_density_mode(self):
        self.assertEqual(TOKENS["density"]["modes"]["comfortable"]["sidebar_width"],
                         window_module.sidebar_width())
        self.assertEqual(TOKENS["density"]["modes"]["compact"]["sidebar_width"],
                         window_module.sidebar_width(mode="compact"))

    def test_the_page_transition_is_two_hundred_milliseconds(self):
        self.assertEqual(200, window_module.transition_ms())
        self.assertEqual(TOKENS["motion"]["durations"]["page"], window_module.transition_ms())

    def test_the_type_scale_resolves_its_pixel_size(self):
        title = design.type_style("title")
        sizes = json.loads((ROOT / "data" / "design" / "tokens.json")
                           .read_text(encoding="utf-8"))["font"]["sizes"]
        self.assertEqual(sizes[title["size"]], title["px"])

    def test_a_token_the_record_does_not_carry_is_a_sentence(self):
        with self.assertRaises(design.DesignError) as caught:
            design.token("icon.badge.diameter")
        self.assertIn("icon/badge/diameter", str(caught.exception))

    def test_a_default_is_only_used_when_it_is_asked_for(self):
        self.assertEqual(99, design.token("icon.badge.diameter", None, 99))
        self.assertIsNone(design.token("icon.badge.diameter", None, None))


class TestTheBadgeGradients(unittest.TestCase):
    """One badge per category, and the category decides the colour."""

    def test_every_category_the_record_names_has_two_stops(self):
        for category in design.badge_categories():
            with self.subTest(category=category):
                start, stop = design.badge_tint(category)
                self.assertRegex(start, r"^#[0-9a-f]{6}$")
                self.assertRegex(stop, r"^#[0-9a-f]{6}$")
                self.assertNotEqual(start, stop, "a one-colour gradient is a flat badge")

    def test_the_tints_are_the_records_own(self):
        for category, spec in TOKENS["icon"]["tints"].items():
            with self.subTest(category=category):
                self.assertEqual((spec["from"], spec["to"]), design.badge_tint(category))

    def test_an_unknown_category_falls_back_to_the_accent(self):
        self.assertEqual(design.badge_tint("neutral"), design.badge_tint("plaid"))

    def test_the_neutral_badge_carries_no_provider(self):
        """The sheet already draws it, and a second provider would be a second copy."""
        self.assertEqual("", surface.badge_css("neutral"))
        self.assertEqual("", surface.badge_css(""))

    def test_a_semantic_badge_carries_its_own_gradient(self):
        css = surface.badge_css("warm")
        start, stop = design.badge_tint("warm")
        self.assertIn(start, css)
        self.assertIn(stop, css)
        self.assertIn("linear-gradient", css)

    def test_every_badge_class_is_in_the_style_record(self):
        for category in design.badge_categories():
            for name in surface.badge_classes(category):
                with self.subTest(category=category, name=name):
                    self.assertIn(name, CLASSES)

    def test_every_category_a_page_draws_has_a_gradient(self):
        """The category each row kind gets is one the record can tint."""
        known = set(design.badge_categories())
        for plan_id in ("home", "about", "appearance", "bar", "shortcuts"):
            plan = HOME if plan_id == "home" else build_page(plan_id, CONTEXT)
            for row in plan.walk():
                self.assertIn(surface.Surface(renderer=_Stub()).category_for(row), known,
                              f"{plan_id}'s row {row.title!r} has no badge gradient")


class TestTheGroupLayouts(unittest.TestCase):
    """Four shapes, and the record and the plan layer agree on them."""

    def test_the_plan_layer_and_the_record_list_the_same_layouts(self):
        self.assertEqual(set(design.group_layouts()), set(GROUP_LAYOUTS))

    def test_every_layout_has_classes_and_a_role(self):
        for layout in design.group_layouts():
            with self.subTest(layout=layout):
                entry = TOKENS["groups"]["layouts"][layout]
                self.assertTrue(entry["role"].strip())
                for name in design.group_classes(layout):
                    self.assertIn(name, CLASSES,
                                  f"{layout} adds {name}, which glass.css does not define")

    def test_a_layout_the_record_does_not_carry_is_refused(self):
        from iarch_settings.pages.plan import Group, PlanError

        with self.assertRaises(PlanError):
            Group("x", layout="carousel")
        with self.assertRaises(design.DesignError):
            design.group_classes("carousel")

    def test_home_uses_a_hero_a_tile_grid_and_a_strip(self):
        layouts = {group.layout for group in HOME.groups}
        self.assertIn("hero", layouts)
        self.assertIn("tiles", layouts)
        self.assertIn("status", layouts)

    def test_no_page_has_two_heroes(self):
        limit = TOKENS["groups"]["max_hero_per_page"]
        for spec in PAGES:
            plan = build_page(spec.id, CONTEXT)
            heroes = [group for group in plan.groups if group.layout == "hero"]
            self.assertLessEqual(len(heroes), limit,
                                 f"{spec.id} draws {len(heroes)} heroes and the record allows "
                                 f"{limit}")


class TestTheStatusStrip(unittest.TestCase):
    """A pill with no answer is not drawn, and the strip reads as one line."""

    def test_a_pill_with_no_value_is_dropped(self):
        pills = surface.strip_pills([("CPU", "12%"), ("Disk", None), ("Uptime", "")])
        self.assertEqual([("CPU", "12%")], pills)

    def test_the_strip_reads_as_one_line(self):
        self.assertEqual("CPU 12%  ·  Uptime 3h",
                         surface.strip_text([("CPU", "12%"), ("Uptime", "3h")]))

    def test_the_strip_drops_the_same_pills_the_widget_does(self):
        """One rule, two readers: the text and the widget cannot disagree."""
        pairs = home.status_strip()
        drawn = [label for label, value in pairs if value]
        self.assertEqual(drawn, [label for label, _ in surface.strip_pills(pairs)])

    def test_a_dropped_pill_keeps_its_row_above(self):
        """What the strip drops, the page's own state rows still carry."""
        for label in ("Memory", "Processor", "Uptime"):
            with self.subTest(label=label):
                self.assertTrue(any(row.title == label for row in HOME.walk()))


class TestTheEmptyStates(unittest.TestCase):
    """Four kinds, each with a sentence and a glyph the icon set can draw."""

    def test_every_kind_is_in_the_token_record(self):
        self.assertEqual(set(design.empty_kinds()), set(design.EMPTY_STATES))

    def test_every_empty_glyph_is_in_the_icon_allowlist(self):
        for kind in design.empty_kinds():
            with self.subTest(kind=kind):
                icon = design.empty_state(kind)["icon"]
                self.assertIn(icon, ADWAITA["icons"]["names"],
                              f"the {kind} state draws {icon}, which the record does not verify")

    def test_every_kind_has_a_title_and_a_sentence(self):
        for kind in design.empty_kinds():
            with self.subTest(kind=kind):
                state = design.empty_state(kind)
                self.assertTrue(state["title"].strip())
                self.assertTrue(state["body"].strip())

    def test_a_kind_the_record_does_not_list_is_refused(self):
        with self.assertRaises(design.DesignError):
            design.empty_state("melted")
        with self.assertRaises(design.DesignError):
            surface.state_classes("melted")

    def test_the_classes_name_the_kind(self):
        self.assertEqual(("iarch-empty-state", "iarch-empty-error"),
                         surface.state_classes("error"))
        for kind in design.empty_kinds():
            for name in surface.state_classes(kind):
                self.assertIn(name, CLASSES)


class TestTheMotionRule(unittest.TestCase):
    """Reduced motion is decided before the class is added, not after."""

    def test_the_class_names_are_the_sheets(self):
        for name in (surface.HEADER_CLASS, window_module.SIDEBAR_CLASS,
                     window_module.TRANSITION_CLASS, window_module.NAV_ROW_CLASS,
                     window_module.NAV_INDICATOR_CLASS):
            with self.subTest(name=name):
                self.assertIn(name, CLASSES)

    def test_the_transition_class_is_the_records_name(self):
        self.assertEqual("iarch-page-transition", window_module.TRANSITION_CLASS)
        self.assertEqual(TOKENS["motion"]["durations"]["page"],
                         design.motion_ms("page"))

    def test_a_window_that_reduced_motion_adds_no_transition_class(self):
        window = window_module.Window.__new__(window_module.Window)
        window.reduced_motion = True
        window.renderer = _Stub()
        self.assertFalse(window.transition_page(_Page()))

    def test_a_window_with_motion_asks_for_the_class(self):
        window = window_module.Window.__new__(window_module.Window)
        window.reduced_motion = False
        window.renderer = _Stub()
        window.root = ROOT
        self.assertTrue(window.transition_page(_Page()))
        self.assertIn(window_module.TRANSITION_CLASS, window.renderer.added)

    def test_the_reduced_duration_the_record_states_is_zero(self):
        for role, value in TOKENS["motion"]["reduce_motion"]["durations"].items():
            self.assertEqual(0, value, f"reduce-motion leaves {role} at {value}ms")

    def test_density_mode_falls_back_rather_than_raising(self):
        self.assertEqual("comfortable", window_module.density_mode_for({}))
        self.assertEqual("compact",
                         window_module.density_mode_for({"appearance": {"density": "compact"}}))
        self.assertEqual("comfortable",
                         window_module.density_mode_for({"appearance": {"density": "dense"}}))

    def test_the_default_density_adds_no_class(self):
        self.assertEqual("", design.density_class("comfortable"))
        self.assertEqual("iarch-density-compact", design.density_class("compact"))


class TestHomeSThreeShapes(unittest.TestCase):
    """The hero, the tiles and the strip are rows, not new kinds of control."""

    def test_every_tile_is_a_button_row_with_an_action(self):
        tiles = [group for group in HOME.groups if group.layout == "tiles"]
        self.assertEqual(1, len(tiles))
        actions = []
        for row in tiles[0].rows:
            self.assertEqual("button", row.kind)
            self.assertTrue(row.action)
            self.assertTrue(row.icon)
            actions.append(row.action)
        self.assertEqual(sorted(set(actions)), sorted(actions), "a quick action is offered twice")

    def test_every_tile_action_is_an_action_the_page_already_carries(self):
        named = {action for _, action, _ in
                 ((label, action, icon) for action, label, icon in
                  ((action, label, home.QUICK_ICONS[action])
                   for action, label in home.QUICK_ACTIONS))}
        elsewhere = {row.action for row in HOME.walk()
                     if row.kind == "button" and row.action not in named}
        self.assertTrue(elsewhere, "the tiles are the only buttons, so they are not shortcuts")
        for action in sorted(named):
            self.assertNotIn(action, elsewhere,
                             f"{action} is a tile and a separate button, which is two copies")

    def test_every_quick_action_has_an_icon_and_every_icon_an_action(self):
        self.assertEqual({action for action, _ in home.QUICK_ACTIONS},
                         set(home.QUICK_ICONS))

    def test_every_quick_action_icon_is_either_vendored_or_an_allowed_adwaita_name(self):
        for action, icon in home.QUICK_ICONS.items():
            with self.subTest(action=action):
                self.assertIn(icon, ADWAITA["icons"]["names"])

    def test_the_hero_holds_the_preview_row_and_the_look(self):
        hero = next(group for group in HOME.groups if group.layout == "hero")
        kinds = [row.kind for row in hero.rows]
        self.assertIn("flow", kinds)
        preview = next(row for row in hero.rows if row.kind == "flow")
        self.assertIn("iarch-glass-preview", preview.style_classes,
                      "the preview row is what the exemption from 'a flow row needs tiles' "
                      "is about, and the class is how it says so")
        self.assertIn("Theme", [row.title for row in hero.rows])

    def test_the_hero_has_at_most_one_flow_row(self):
        for spec in PAGES:
            plan = build_page(spec.id, CONTEXT)
            for group in plan.groups:
                if group.layout != "hero":
                    continue
                flows = [row for row in group.rows if row.kind == "flow"]
                self.assertLessEqual(len(flows), 1,
                                      f"{spec.id}'s hero has {len(flows)} previews")

    def test_home_has_no_row_problems(self):
        self.assertEqual([], HOME.problems(CONTEXT))

    def test_every_page_still_has_no_row_problems(self):
        for spec in PAGES:
            with self.subTest(page=spec.id):
                plan = build_page(spec.id, CONTEXT)
                self.assertEqual([], plan.problems(CONTEXT), f"{spec.id} has row problems")

    def test_the_strip_reads_the_page_s_own_readers(self):
        pairs = dict(home.status_strip())
        self.assertEqual(home.memory_text() or "", pairs["Memory"])
        self.assertEqual(home.processor_text() or "", pairs["Processor"])

    def test_the_preview_is_a_presets_colours_not_a_picker(self):
        """A swatch is read from the preset, and the row that holds it is not a choice."""
        row = next(row for group in HOME.groups if group.layout == "hero"
                   for row in group.rows if row.kind == "flow")
        self.assertTrue(row.setting, "the preview row still has to be a valid plan row")
        swatches = home.theme_preview()
        self.assertTrue(swatches, "the shipped preset draws no colours")
        for identifier, label in swatches:
            self.assertTrue(identifier.strip() and label.strip())


class TestTheIconChain(unittest.TestCase):
    """A name is looked up through three steps, and the first is the vendored file."""

    def test_the_first_name_is_the_vendored_symbol(self):
        self.assertEqual("iarch-home-symbolic", design.icon_chain("user-home-symbolic")[0])
        self.assertEqual("iarch-home-symbolic", design.icon_chain("home")[0])

    def test_the_second_name_is_the_adwaita_one_it_replaces(self):
        chain = design.icon_chain("github")
        self.assertEqual("iarch-github-symbolic", chain[0])
        self.assertIn("github-symbolic", chain[1:])

    def test_the_last_step_is_always_a_picture_of_a_missing_icon(self):
        for name in ("home", "github", "nothing-like-this"):
            with self.subTest(name=name):
                self.assertEqual("image-missing", design.icon_chain(name)[-1])

    def test_every_page_icon_resolves_to_a_vendored_file(self):
        for spec in PAGES:
            with self.subTest(page=spec.id):
                first = design.icon_chain(spec.icon)[0]
                self.assertTrue((ROOT / "assets" / "icons" / f"{first}.svg").is_file(),
                                f"{spec.id} asks for {first} and it is not vendored")

    def test_one_file_per_record_entry_and_no_more(self):
        """Two files per entry -- the symbol and the full-colour badge art -- and no others.

        ``tools/vendor_icons.py`` writes both from the same outline, so a count that is
        twice the record's is the assertion that nothing was left over from a name the
        record has since lost.
        """
        files = {path.name for path in (ROOT / "assets" / "icons").glob("iarch-*.svg")}
        expected = {f"iarch-{name}-symbolic.svg" for name in ICONS["icons"]}
        expected |= {f"iarch-{name}.svg" for name in ICONS["icons"]}
        self.assertEqual(sorted(expected), sorted(files))


class _Page:
    """A page stand-in that answers ``get_child()`` the way ``Adw.NavigationPage`` does."""

    def __init__(self) -> None:
        self.child = _Widget()

    def get_child(self) -> Any:
        return self.child


class _Widget:
    """A widget stand-in that remembers the classes it was given."""

    def __init__(self) -> None:
        self.classes: List[str] = []

    def add_css_class(self, name: str) -> None:
        self.classes.append(name)

    def remove_css_class(self, name: str) -> None:
        if name in self.classes:
            self.classes.remove(name)


class _Stub:
    """A renderer stand-in with the four methods the surface calls while answering."""

    def __init__(self) -> None:
        self.added: List[str] = []

    def add_class(self, widget: Any, name: str) -> None:
        self.added.append(name)
        if hasattr(widget, "add_css_class"):
            widget.add_css_class(name)

    def remove_class(self, widget: Any, name: str) -> None:
        if hasattr(widget, "remove_css_class"):
            widget.remove_css_class(name)

    def visible(self, row: Any) -> bool:
        return True

    def maybe(self, name: str, *args: Any) -> Any:
        return None


if __name__ == "__main__":
    unittest.main()


class TestRightToLeft(unittest.TestCase):
    """No widget names a physical side, so a right-to-left session draws correctly.

    GTK's margins and padding have been *start/end* since GTK 3, and the old
    ``left``/``right`` names are the ones that silently do not mirror. This is a source
    scan rather than a run, because a wrong margin is invisible in an LTR session and the
    scan is the only check that can be made on a machine with no display.
    """

    PACKAGE = Path(__file__).resolve().parents[1] / "iarch" / "settings-app" / "iarch_settings"

    def setUp(self) -> None:
        self.sources = {path: path.read_text(encoding="utf-8")
                        for path in sorted(self.PACKAGE.rglob("*.py"))}

    def test_no_widget_sets_a_physical_margin(self):
        offending = [path.name for path, text in self.sources.items()
                     if "set_margin_left" in text or "set_margin_right" in text
                     or "margin-left" in text or "margin-right" in text]
        self.assertEqual([], offending, "a physical margin does not mirror in an RTL session")

    def test_no_widget_pads_a_physical_side(self):
        offending = [path.name for path, text in self.sources.items()
                     if "padding-left" in text or "padding-right" in text]
        self.assertEqual([], offending)

    def test_alignment_is_start_or_centre_and_never_a_physical_edge(self):
        offending = [path.name for path, text in self.sources.items()
                     if "Gtk.Align.LEFT" in text or "Gtk.Align.RIGHT" in text]
        self.assertEqual([], offending, "Gtk.Align.START and END are the ones that mirror")
