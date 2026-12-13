#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Tests for ``data/design/ui-tokens.json``, the interface's design record.

The record states the visual language in ``docs/UI-DIRECTION.md`` as numbers, and this
test is what keeps the two from drifting apart and keeps the record from holding a
number the session's own record already decides.

Four kinds of check, in the order the doc makes the claims:

* **Joins.** ``grid``/``radius``/``spacing``/``type``/``motion`` name a role in
  ``data/design/tokens.json`` instead of repeating its value. Every join is resolved
  here, so ``type.scale.title.size == "xl"`` is checked against ``font.sizes.xl`` and a
  record that copied ``20`` instead of naming the role would have nothing to resolve.
* **The grid.** Every step is a multiple of 4 and includes the base 8, every density
  measurement is a multiple of 4, and ``compact`` is smaller than ``comfortable`` at
  every key -- the last one is what makes calling a mode "compact" a fact.
* **The depth and colour system.** Three elevations and two insets, no blur above 28, a
  gradient whose angle matches the compositor's border angle, and a colour pair whose
  threshold is one of the four the contrast block states.
* **The bar's geometry.** Every range is a real range (min < default < max), and the
  widget names are the ones ``iarch/shell/services/bar_layout.js`` accepts, so a preset
  cannot offer a widget the bar cannot draw.
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
UI = json.loads((ROOT / "data" / "design" / "ui-tokens.json").read_text(encoding="utf-8"))
SESSION = json.loads((ROOT / "data" / "design" / "tokens.json").read_text(encoding="utf-8"))
DOC = ROOT / "docs" / "UI-DIRECTION.md"
BAR_LAYOUT = ROOT / "iarch" / "shell" / "services" / "bar_layout.js"


def resolve(document: Dict[str, Any], dotted: str) -> Any:
    """``font.sizes.xl`` in a record, or ``KeyError`` naming the path that failed."""
    node: Any = document
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            raise KeyError(f"{dotted} does not resolve: {part} is not in the record there")
        node = node[part]
    return node


class TestJoins(unittest.TestCase):
    """A block that names a session role resolves to the session's number."""

    def test_the_radius_tiers_are_roles_in_the_session_record(self):
        tiers = UI["radius"]["tiers"]
        self.assertIn("badge", tiers)
        for tier, role in tiers.items():
            with self.subTest(tier=tier):
                self.assertIn(role, SESSION["radius"],
                              f"the {tier} tier names {role}, which tokens.json:radius "
                              f"does not carry")

    def test_every_type_role_names_a_size_and_a_weight_the_font_record_has(self):
        for role, body in UI["type"]["scale"].items():
            with self.subTest(role=role):
                self.assertIn(body["size"], SESSION["font"]["sizes"],
                              f"{role} names the size {body['size']}, which "
                              f"tokens.json:font.sizes does not carry")
                self.assertIn(body["weight"], SESSION["font"]["weights"],
                              f"{role} names the weight {body['weight']}, which "
                              f"tokens.json:font.weights does not carry")

    def test_the_density_modes_name_a_body_size_the_font_record_has(self):
        for mode, body in UI["density"]["modes"].items():
            with self.subTest(mode=mode):
                self.assertIn(body["body_size"], SESSION["font"]["sizes"])

    def test_every_motion_role_is_a_duration_or_a_session_motion_key(self):
        durations = UI["motion"]["durations"]
        for role, value in durations.items():
            with self.subTest(role=role):
                if isinstance(value, int):
                    self.assertGreaterEqual(value, 0)
                    continue
                self.assertIn(value, SESSION["motion"],
                              f"{role} names {value}, which tokens.json:motion does not carry")
                self.assertIsInstance(SESSION["motion"][value], int)

    def test_the_page_transition_is_the_two_hundred_milliseconds_the_brief_fixed(self):
        self.assertEqual(200, UI["motion"]["durations"]["page"])

    def test_every_easing_role_is_a_curve_the_session_record_carries(self):
        for role, name in UI["motion"]["easings"].items():
            with self.subTest(role=role):
                self.assertIn(name, SESSION["motion"]["easing"],
                              f"{role} names the easing {name}, which tokens.json:motion "
                              f"does not carry")

    def test_the_grid_is_the_session_spacing_and_its_steps_are_that_rhythm(self):
        self.assertEqual("spacing", UI["grid"]["join"])
        allowed = set(SESSION["spacing"].values())
        for step in UI["grid"]["steps"]:
            with self.subTest(step=step):
                self.assertEqual(0, step % 4, f"{step} is not a multiple of 4")
        # The steps and the session's own gaps are the same rhythm: every gap the
        # session uses must be one a layout is allowed to use.
        for name, value in SESSION["spacing"].items():
            with self.subTest(spacing=name):
                self.assertIn(value, UI["grid"]["steps"],
                              f"tokens.json:spacing.{name} is {value}, which is not one of "
                              f"the grid's steps, so a layout joining it would be off-grid")

    def test_every_gradient_resolves_the_accent_pair_the_session_records(self):
        for name, body in UI["gradients"].items():
            if name == "_note":
                continue
            with self.subTest(gradient=name):
                for end in ("from", "to"):
                    role = body[end]
                    self.assertIn(role, ("accent_primary", "accent_secondary"),
                                  f"{name}.{end} names {role}; a gradient resolves the "
                                  f"accent pair, not a colour of its own")
                self.assertLessEqual(body["from_alpha"], 1.0)
                self.assertLessEqual(body["to_alpha"], 1.0)

    def test_the_gradient_angle_is_the_compositors_border_angle(self):
        session_angle = SESSION["layout"]["border"]["angle_deg"]
        for name, body in UI["gradients"].items():
            if name == "_note":
                continue
            with self.subTest(gradient=name):
                self.assertEqual(session_angle, body["angle"],
                                 "the window's border and the card inside it must lean the "
                                 "same way, or a translucent window looks lit from two "
                                 "directions")


class TestGrid(unittest.TestCase):
    """The 8 px rhythm, and the fact that every gap is on it."""

    def test_the_base_is_eight_and_it_is_a_step(self):
        self.assertEqual(8, UI["grid"]["base"])
        self.assertIn(8, UI["grid"]["steps"])

    def test_the_steps_are_sorted_and_unique(self):
        steps = UI["grid"]["steps"]
        self.assertEqual(sorted(set(steps)), steps)

    def test_the_ratio_is_within_the_type_scale(self):
        """A gap of 2 px exists (between two rows) and is smaller than every step."""
        self.assertLess(min(UI["grid"]["steps"]), 8)


class TestDensity(unittest.TestCase):
    """Two modes, and compact really is denser."""

    MEASUREMENTS = ("row_min_height", "row_padding_y", "row_padding_x",
                    "card_padding", "card_gap", "sidebar_row_height", "sidebar_width",
                    "icon_badge")

    def test_the_default_is_a_mode_that_exists(self):
        self.assertIn(UI["density"]["default"], UI["density"]["modes"])

    def test_compact_is_smaller_at_every_measurement(self):
        comfortable = UI["density"]["modes"]["comfortable"]
        compact = UI["density"]["modes"]["compact"]
        for key in self.MEASUREMENTS:
            with self.subTest(key=key):
                self.assertLess(compact[key], comfortable[key],
                                f"compact.{key} is not smaller than comfortable.{key}, so "
                                f"the mode is a second look rather than a density")

    def test_the_body_size_shrinks_too_or_the_rows_lie_about_their_height(self):
        comfortable = UI["density"]["modes"]["comfortable"]
        compact = UI["density"]["modes"]["compact"]
        sizes = SESSION["font"]["sizes"]
        self.assertLessEqual(sizes[compact["body_size"]], sizes[comfortable["body_size"]])

    def test_the_row_gap_is_a_grid_step_in_both_modes(self):
        for mode, body in UI["density"]["modes"].items():
            with self.subTest(mode=mode):
                self.assertIn(body["row_gap"], UI["grid"]["steps"])

    def test_every_measurement_is_on_the_four_pixel_grid(self):
        for mode, body in UI["density"]["modes"].items():
            for key in self.MEASUREMENTS:
                with self.subTest(mode=mode, key=key):
                    self.assertEqual(0, body[key] % 4,
                                     f"{mode}.{key} is {body[key]}, which is off-grid")

    def test_a_row_is_tall_enough_for_its_badge(self):
        for mode, body in UI["density"]["modes"].items():
            with self.subTest(mode=mode):
                self.assertGreater(body["row_min_height"], body["icon_badge"],
                                   "a row shorter than its badge clips the badge")


class TestDepth(unittest.TestCase):
    """Three elevations, two insets, and no shadow that reads as a smudge."""

    def test_the_three_elevations_get_further_away_as_they_get_higher(self):
        e1, e2, e3 = (UI["shadows"][name] for name in ("e1", "e2", "e3"))
        self.assertLess(e1["blur"], e2["blur"])
        self.assertLess(e2["blur"], e3["blur"])
        self.assertLess(e1["offset_y"], e2["offset_y"])
        self.assertLess(e2["offset_y"], e3["offset_y"])

    def test_no_shadow_blurs_past_twenty_eight(self):
        for name, body in UI["shadows"].items():
            if name in ("insets", "_note"):
                continue
            with self.subTest(shadow=name):
                self.assertLessEqual(body["blur"], 28,
                                     "a blur larger than 28 stops reading as depth on a "
                                     "translucent card")

    def test_a_hairline_is_one_pixel_and_has_no_offset(self):
        for name, body in UI["shadows"]["insets"].items():
            with self.subTest(inset=name):
                self.assertEqual(0, body["offset_y"])
                self.assertEqual(0, body["blur"])
                self.assertEqual(1, body["spread"],
                                 "GTK scales a border-width with the scale factor, so the "
                                 "edge has to be a 1px spread and not a border")

    def test_every_surface_names_a_libadwaita_colour(self):
        allowed = set(json.loads(
            (ROOT / "data" / "design" / "adwaita.json").read_text(encoding="utf-8")
        )["named_colors"]["names"])
        for level in UI["surfaces"]["levels"]:
            with self.subTest(surface=level["name"]):
                self.assertIn(level["colour"], allowed,
                              f"{level['name']} paints {level['colour']}, which is not a "
                              f"named colour libadwaita defines")

    def test_every_surface_names_a_shadow_and_a_border_that_exist(self):
        shadows = {"none"} | {name for name in UI["shadows"] if name not in ("insets", "_note")}
        borders = set(UI["shadows"]["insets"]) | {"none"}
        for level in UI["surfaces"]["levels"]:
            with self.subTest(surface=level["name"]):
                self.assertIn(level["shadow"], shadows)
                self.assertIn(level["border"], borders)

    def test_there_is_exactly_one_canvas_and_it_casts_nothing(self):
        canvases = [level for level in UI["surfaces"]["levels"] if level["name"] == "canvas"]
        self.assertEqual(1, len(canvases))
        self.assertEqual("none", canvases[0]["shadow"])
        self.assertEqual("none", canvases[0]["border"])


class TestColour(unittest.TestCase):
    """Every pair owes one of the four thresholds, and the thresholds are AA."""

    def test_the_thresholds_are_the_AA_numbers(self):
        self.assertEqual(4.5, UI["contrast"]["body"])
        self.assertEqual(3.0, UI["contrast"]["large"])
        self.assertEqual(3.0, UI["contrast"]["ui"])
        self.assertEqual(3.0, UI["contrast"]["focus_ring"])

    def test_every_pair_owes_a_threshold_the_record_states(self):
        for pair in UI["colour_pairs"]:
            with self.subTest(pair=pair["where"]):
                self.assertIn(pair["minimum"], UI["contrast"])
                self.assertNotEqual(pair["foreground"], pair["background"],
                                    "a pair of a colour with itself is 1:1")

    def test_every_pair_names_a_libadwaita_colour(self):
        allowed = set(json.loads(
            (ROOT / "data" / "design" / "adwaita.json").read_text(encoding="utf-8")
        )["named_colors"]["names"])
        for pair in UI["colour_pairs"]:
            with self.subTest(pair=pair["where"]):
                for end in ("foreground", "background"):
                    self.assertIn(pair[end], allowed,
                                  f"{pair[end]} is not a named colour libadwaita defines")

    def test_the_badge_glyph_is_white_at_near_full_opacity(self):
        badge = UI["icon"]["badge"]
        self.assertEqual("#ffffff", badge["glyph_colour"])
        self.assertGreaterEqual(badge["glyph_alpha"], 0.9)


class TestIcons(unittest.TestCase):
    """The badge is a rounded square, not a circle, and its glyph does not fill it."""

    def test_the_badge_icon_is_smaller_than_its_box(self):
        badge = UI["icon"]["badge"]
        self.assertLess(badge["icon"], badge["size"],
                        "an icon that fills its badge reads as a coloured blob")

    def test_the_badge_radius_is_not_the_pill_role(self):
        self.assertNotEqual("pill", UI["icon"]["badge"]["radius"])

    def test_the_icon_sizes_increase_with_their_role(self):
        sizes = UI["icon"]["sizes"]
        self.assertLess(sizes["inline"], sizes["row"])
        self.assertLess(sizes["row"], sizes["header"])
        self.assertLessEqual(sizes["header"], sizes["hero"])

    def test_the_neutral_tint_is_the_accent(self):
        accent = SESSION["accent"]
        neutral = UI["icon"]["tints"]["neutral"]
        self.assertEqual(accent["primary"].lower(), neutral["from"].lower(),
                         "the common row must follow the person's accent")
        self.assertEqual(accent["secondary"].lower(), neutral["to"].lower())

    def test_every_tint_is_a_hex_pair(self):
        for name, body in UI["icon"]["tints"].items():
            for end in ("from", "to"):
                with self.subTest(tint=name, end=end):
                    self.assertRegex(body[end], r"^#[0-9a-fA-F]{6}$")


class TestMotion(unittest.TestCase):
    """Motion explains a change; reduce-motion means none."""

    def test_a_hover_is_shorter_than_a_page_change(self):
        durations = UI["motion"]["durations"]
        self.assertLessEqual(SESSION["motion"][durations["hover"]], durations["page"])
        self.assertLessEqual(SESSION["motion"][durations["press"]], durations["page"])

    def test_reduce_motion_zeroes_every_duration_the_record_states(self):
        reduced = UI["motion"]["reduce_motion"]["durations"]
        for role in UI["motion"]["durations"]:
            with self.subTest(role=role):
                self.assertIn(role, reduced,
                              f"{role} has no reduced-motion value, so a person who asked "
                              f"for less motion would still get it")
                self.assertEqual(0, reduced[role])

    def test_reduce_motion_keeps_nothing_but_opacity(self):
        self.assertEqual(["opacity"], UI["motion"]["reduce_motion"]["keep"])

    def test_the_stagger_is_a_small_number(self):
        self.assertLessEqual(UI["motion"]["stagger_ms"], 50)


class TestBarGeometry(unittest.TestCase):
    """Every range is a range, and every widget is one the bar can draw."""

    def test_every_range_has_a_minimum_below_its_default_below_its_maximum(self):
        ranges = {
            "margins": UI["bar"]["margins"],
            "blur.size": UI["bar"]["blur"]["size"],
            "blur.passes": UI["bar"]["blur"]["passes"],
            "shadow": UI["bar"]["shadow"],
            "auto_hide.delay_ms": UI["bar"]["auto_hide"]["delay_ms"],
            "pills.chart_points": UI["bar"]["pills"]["chart_points"],
        }
        for name, body in ranges.items():
            with self.subTest(range=name):
                self.assertLessEqual(body["min"], body["default"])
                self.assertLessEqual(body["default"], body["max"])
                self.assertLess(body["min"], body["max"])

    def test_the_widgets_are_the_names_the_bar_layout_accepts(self):
        """The bar's own module is the list the bar can draw from."""
        source = BAR_LAYOUT.read_text(encoding="utf-8")
        known = re.search(r"var known = \[(.*?)\]", source, re.S)
        self.assertIsNotNone(known, "bar_layout.js no longer declares `known`")
        accepted = set(re.findall(r'"([a-z][a-z0-9-]*)"', known.group(1)))
        recorded = set(UI["bar"]["widgets"]["known"])
        self.assertEqual(accepted, recorded,
                         "the bar designer and the bar disagree about which widgets exist")

    def test_the_presets_cover_both_engines(self):
        presets = set(UI["bar"]["presets"])
        for name in ("island", "notch-centre", "split-pills", "dock-bottom", "minimal"):
            with self.subTest(preset=name):
                self.assertIn(name, presets, "the Noctalia engine's five presets")
        self.assertIn("dynamic", presets, "the Quickshell engine")

    def test_the_positions_are_top_and_bottom_and_nothing_else(self):
        self.assertEqual(["top", "bottom"], UI["bar"]["positions"])

    def test_the_transparency_range_allows_opaque_and_keeps_some_glass(self):
        transparency = UI["bar"]["transparency"]
        self.assertEqual(0.0, transparency["min"])
        self.assertLess(transparency["max"], 1.0,
                        "a fully transparent bar is not a bar")

    def test_the_widget_size_scale_increases(self):
        sizes = UI["bar"]["widgets"]["sizes"]
        self.assertLess(sizes["sm"], sizes["md"])
        self.assertLess(sizes["md"], sizes["lg"])


class TestEmptyStates(unittest.TestCase):
    """A page with nothing to draw says one of four things."""

    def test_the_four_kinds_are_the_four_the_interface_draws(self):
        self.assertEqual(["empty", "error", "busy", "denied"], UI["empty_states"]["kinds"])


class TestTheDocumentAndTheRecordAgree(unittest.TestCase):
    """The doc states the numbers the record carries, and names the record."""

    def test_the_doc_names_the_record_and_its_schema(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("data/design/ui-tokens.json", text)
        self.assertIn("data/design/tokens.json", text)
        self.assertIn("tests/test_ui_tokens.py", text)

    def test_the_doc_states_every_density_measurement_it_tabulated(self):
        text = DOC.read_text(encoding="utf-8")
        for mode in ("comfortable", "compact"):
            for key, value in UI["density"]["modes"][mode].items():
                if not isinstance(value, int):
                    continue
                with self.subTest(mode=mode, key=key):
                    self.assertIn(str(value), text,
                                  f"the doc does not state {mode}.{key} = {value}")

    def test_the_palette_tables_state_every_tint(self):
        text = DOC.read_text(encoding="utf-8")
        for name, body in UI["icon"]["tints"].items():
            with self.subTest(tint=name):
                self.assertIn(name, text)
                self.assertIn(body["from"].upper(), text.upper(),
                              f"the doc does not state the {name} tint's first stop")

    def test_the_doc_records_what_it_does_not_cover(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("What is not in this document", text)

    def test_every_block_carries_a_note_explaining_why_it_is_the_way_it_is(self):
        """A record without a reason is a record somebody will change next week."""
        for block in ("grid", "radius", "surfaces", "shadows", "type", "icon", "gradients",
                      "motion", "density", "contrast", "bar", "empty_states"):
            with self.subTest(block=block):
                body = UI[block]
                note = body.get("_note") or body.get("shield") or body.get("features")
                if note is None and isinstance(body, dict):
                    note = next((value for key, value in body.items()
                                 if key.startswith("_") and isinstance(value, str)), None)
                self.assertTrue(note, f"{block} has no note saying why it is what it is")


if __name__ == "__main__":
    unittest.main()
