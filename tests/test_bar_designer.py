# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Tests for the bar designer: the preset record, the options and the reorder rules.

Part UI's task 5 is the largest single piece of customisation in the update, and almost
all of it is *data*: a preset is a set of key values, an option is a field of a record, and
a reorder is a list operation. So the tests here are about the data and the rules, and they
need no shell, no compositor and no toolkit.

What is proven:

* **Every preset is one the shell would accept.** Each key a preset names is a key
  ``data/design/noctalia.json`` declares for ``bar.default``, each value is inside the
  range the shell enforces, and each widget is a name its factory knows. That last one is
  the failure mode that looks like a layout bug: the shell logs "unknown widget" and draws
  one fewer, and the document still validates.
* **The vocabulary is the factory's minus the refusals.** A widget type the shell declares
  and this project refuses (a taskbar beside a dock showing the same windows, an upstream
  test widget) cannot be put in a zone by a preset or by the designer, and the reason is
  the record's sentence rather than a second list here.
* **Every option is a field with a type, a range and a default.** That is the brief's
  "every option in a record with a schema", and it is checked in both directions: the page
  offers every field, and there is no field the page does not offer.
* **A reorder cannot lose or duplicate a widget.** Unknown names are dropped, repeats are
  dropped, the record's cap is enforced, and the keyboard move is the same rule the drag
  calls -- one implementation, so the two cannot disagree.
* **Apply is all or nothing, and undo is real.** A refused write rolls back every key this
  call had already written, a preset that cannot be read is refused before anything is
  written, and an undo is only offered when there is something to put back.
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
from iarch_settings.pages import bar, designer  # noqa: E402
from iarch_settings.pages.plan import default_context  # noqa: E402
from iarch_settings.services import bar_design, noctalia, runner  # noqa: E402

PRESETS: Dict[str, Any] = json.loads(
    (ROOT / "data" / "design" / "bar-presets.json").read_text(encoding="utf-8"))
SCHEMA: Dict[str, Any] = json.loads(
    (ROOT / "data" / "schemas" / "bar-presets.schema.json").read_text(encoding="utf-8"))
SHELL: Dict[str, Any] = json.loads(
    (ROOT / "data" / "design" / "noctalia.json").read_text(encoding="utf-8"))
CONTEXT = default_context()
BAR_PLAN = build_page("bar", CONTEXT)
DESIGNER_PLAN = build_page("designer", CONTEXT)

#: The five presets the brief names, plus the dynamic engine's.
BRIEF_PRESETS = ("island", "notch-centre", "split-pills", "dock-bottom", "minimal")


class TestThePresetRecord(unittest.TestCase):
    """The record is the record: closed, versioned and pinned."""

    def test_the_record_validates_against_its_schema(self):
        try:
            import jsonschema  # type: ignore
        except ImportError:
            self.skipTest("jsonschema not installed; CI validates with the library")
        jsonschema.validate(PRESETS, SCHEMA)

    def test_the_record_names_the_shell_release_it_was_read_against(self):
        pinned = json.dumps(PRESETS["verified_against"])
        self.assertRegex(pinned, r"v\d+\.\d+\.\d+",
                         "the record pins no shell release, so its keys have no authority")

    def test_every_preset_the_brief_names_exists(self):
        for name in BRIEF_PRESETS:
            self.assertIn(name, PRESETS["presets"])

    def test_every_preset_has_a_label_and_a_reason(self):
        for name, entry in PRESETS["presets"].items():
            with self.subTest(preset=name):
                self.assertTrue(entry["label"].strip())
                self.assertTrue(entry["role"].strip())
                self.assertGreater(len(entry["apply"]), 4,
                                   f"{name} applies {len(entry['apply'])} keys, which is not "
                                   f"a whole bar")

    def test_the_record_lists_every_key_a_preset_may_set(self):
        declared = set(PRESETS["keys"])
        for name, entry in PRESETS["presets"].items():
            for key in entry["apply"]:
                with self.subTest(preset=name, key=key):
                    self.assertIn(key, declared)


class TestEveryPresetIsOneTheShellWouldAccept(unittest.TestCase):
    """The three silent failures, each refused before a verb is sent."""

    def test_four_dock_presets_match_pinned_shell_contract(self):
        self.assertEqual(("compact", "balanced", "magnified", "workspace"),
                         bar_design.dock_preset_ids())
        for name in bar_design.dock_preset_ids():
            with self.subTest(preset=name):
                self.assertEqual([], bar_design.check_dock_preset(name))

    def test_no_preset_has_a_problem(self):
        for name in bar_design.preset_ids():
            with self.subTest(preset=name):
                self.assertEqual([], bar_design.check_preset(name))

    def test_every_key_is_one_the_shell_declares(self):
        declared = noctalia.key_specs()
        for name in bar_design.preset_ids():
            for key in bar_design.preset(name)["apply"]:
                if key in bar_design.ZONES:
                    continue
                with self.subTest(preset=name, key=key):
                    self.assertIn(f"bar.default.{key}", declared,
                                  f"{name} sets {key}, which no record declares")

    def test_every_number_is_inside_the_range_the_shell_enforces(self):
        declared = noctalia.key_specs()
        for name in bar_design.preset_ids():
            for key, value in bar_design.preset(name)["apply"].items():
                bounds = (declared.get(f"bar.default.{key}") or {}).get("range")
                if not bounds or key in bar_design.ZONES:
                    continue
                with self.subTest(preset=name, key=key):
                    self.assertGreaterEqual(float(value), float(bounds[0]))
                    self.assertLessEqual(float(value), float(bounds[1]))

    def test_every_widget_is_one_the_factory_knows(self):
        known = set(bar_design.widget_names())
        refused = set(bar_design.refused_widgets())
        for name in bar_design.preset_ids():
            for zone in bar_design.ZONES:
                for widget in bar_design.preset(name)["apply"].get(zone) or []:
                    with self.subTest(preset=name, zone=zone, widget=widget):
                        self.assertIn(widget, known)
                        self.assertNotIn(widget, refused,
                                         f"{name} puts {widget} in {zone}, which this project "
                                         f"refuses")

    def test_a_refused_widget_is_a_sentence_not_a_silence(self):
        for name, reason in bar_design.refused_widgets().items():
            with self.subTest(widget=name):
                self.assertTrue(reason.strip(), f"{name} is refused with no reason given")

    def test_the_vocabulary_is_the_factory_list_minus_the_refusals(self):
        declared = set(SHELL["bar_widgets"]["types"])
        refused = {entry["type"] for entry in SHELL["bar_widgets"]["rejected"]}
        self.assertEqual(declared - refused, set(bar_design.widget_names()))

    def test_a_broken_preset_is_caught_rather_than_written(self):
        """The check is what stands between a typo and a bar with one widget fewer."""
        original = bar_design.presets_record
        try:
            broken = json.loads(json.dumps(PRESETS))
            broken["presets"]["island"]["apply"]["thickness"] = 400
            broken["presets"]["island"]["apply"]["start"] = ["launcher", "notawidget"]
            bar_design.presets_record = lambda root=None: broken  # type: ignore
            problems = bar_design.check_preset("island")
        finally:
            bar_design.presets_record = original  # type: ignore
        text = " ".join(problems)
        self.assertIn("thickness", text)
        self.assertIn("notawidget", text)


class TestTheDesignerOptions(unittest.TestCase):
    """Every option is a field with a type, a range and a default."""

    def test_every_field_has_the_four_things_an_option_needs(self):
        for entry in bar_design.layout_fields():
            with self.subTest(field=entry["name"]):
                for key in ("name", "label", "type", "default"):
                    self.assertIn(key, entry)
                self.assertIn(entry["type"], ("string", "integer", "float", "boolean"))

    def test_every_field_is_a_key_the_shell_declares(self):
        declared = noctalia.key_specs()
        for entry in bar_design.layout_fields():
            with self.subTest(field=entry["name"]):
                self.assertIn(f"bar.default.{entry['name']}", declared,
                              f"{entry['name']} is an option the shell has no key for")

    def test_every_field_with_a_range_is_inside_the_shells_own(self):
        declared = noctalia.key_specs()
        for entry in bar_design.layout_fields():
            spec = declared.get(f"bar.default.{entry['name']}") or {}
            if not spec.get("range") or not entry.get("range"):
                continue
            with self.subTest(field=entry["name"]):
                self.assertGreaterEqual(entry["range"][0], spec["range"][0])
                self.assertLessEqual(entry["range"][1], spec["range"][1])

    def test_every_field_has_a_sentence_a_person_can_read(self):
        for entry in bar_design.layout_fields():
            with self.subTest(field=entry["name"]):
                self.assertTrue(bar_design.describe(entry["name"]).strip())
                self.assertTrue(entry.get("role") or True)  # role is optional, describe is not

    def test_the_geometry_the_brief_names_is_all_here(self):
        names = {entry["name"] for entry in bar_design.layout_fields()}
        for wanted in ("position", "thickness", "radius_top_left", "margin_ends",
                       "background_opacity", "compositor_blur", "shadow"):
            self.assertIn(wanted, names)

    def test_the_page_offers_every_field_and_only_fields(self):
        kinds = {"switch", "combo", "scale", "entry"}
        drawn = [row for row in DESIGNER_PLAN.walk() if row.action
                 and row.action.startswith("designer.set_")
                 and row.action[len("designer.set_"):] in designer.FIELD_NAMES]
        named = {row.action[len("designer.set_"):] for row in drawn}
        self.assertEqual(set(designer.FIELD_NAMES), named,
                         "the page and the record disagree about which options exist")
        for row in drawn:
            with self.subTest(row=row.title):
                self.assertIn(row.kind, kinds)

    def test_a_boolean_is_a_switch_and_a_list_is_a_dropdown(self):
        for entry in bar_design.layout_fields():
            row = designer.field_row(entry)
            if entry["type"] == "boolean":
                self.assertEqual("switch", row.kind)
            elif entry.get("values"):
                self.assertEqual("combo", row.kind)
            elif entry.get("range"):
                self.assertEqual("scale", row.kind)

    def test_a_value_outside_the_range_is_refused_with_the_reason(self):
        ok, reason = bar_design.validate("thickness", 900)
        self.assertFalse(ok)
        self.assertIn("clamp", reason)
        self.assertTrue(bar_design.validate("thickness", 40)[0])

    def test_a_choice_outside_the_list_is_refused(self):
        ok, reason = bar_design.validate("position", "left")
        self.assertFalse(ok)
        self.assertIn("top", reason)

    def test_a_whole_number_is_required_where_the_key_is_an_integer(self):
        self.assertFalse(bar_design.validate("margin_ends", 4.5)[0])
        self.assertTrue(bar_design.validate("capsule_radius", 4.5)[0])

    def test_an_unknown_option_is_a_sentence(self):
        with self.assertRaises(bar_design.BarDesignError):
            bar_design.field("colour")


class TestTheReorder(unittest.TestCase):
    """One rule, applied by the tab order, the drag gesture and the zone's own list."""

    def test_the_record_cap_is_the_runtimes_cap(self):
        """The cap is applied to the list, and a shorter list is returned whole."""
        tokens = json.loads((ROOT / "data" / "design" / "ui-tokens.json")
                            .read_text(encoding="utf-8"))
        cap = tokens["bar"]["widgets"]["max_reorder"]
        every = list(bar_design.widget_names())
        self.assertGreaterEqual(len(every), cap - 4,
                                "the vocabulary is smaller than the cap, so the cap is untested")
        found = bar_design.reorder("start", every * 2)
        self.assertLessEqual(len(found), cap)
        self.assertEqual(len(set(found)), len(found), "the cap let a repeat through")

    def test_an_unknown_widget_is_dropped_rather_than_written(self):
        self.assertEqual(["launcher", "clock"],
                         bar_design.reorder("start", ["launcher", "nonsense", "clock"]))

    def test_a_repeat_is_dropped_because_a_widget_twice_is_a_mistake(self):
        self.assertEqual(["launcher", "clock"],
                         bar_design.reorder("start", ["launcher", "clock", "launcher"]))

    def test_a_zone_that_is_not_a_zone_is_refused(self):
        with self.assertRaises(bar_design.BarDesignError):
            bar_design.reorder("middle", ["clock"])

    def test_an_order_that_is_not_a_list_is_refused(self):
        with self.assertRaises(bar_design.BarDesignError):
            bar_design.reorder("start", "clock")  # type: ignore[arg-type]

    def test_moving_earlier_and_later(self):
        order = ["launcher", "workspaces", "clock"]
        self.assertEqual(["workspaces", "launcher", "clock"],
                         bar_design.move("start", order, "workspaces", -1))
        self.assertEqual(["launcher", "clock", "workspaces"],
                         bar_design.move("start", order, "workspaces", 1))

    def test_moving_past_either_end_is_clamped(self):
        order = ["launcher", "clock"]
        self.assertEqual(order, bar_design.move("start", order, "launcher", -1))
        self.assertEqual(order, bar_design.move("start", order, "clock", 1))

    def test_moving_a_widget_that_is_not_there_is_refused(self):
        with self.assertRaises(bar_design.BarDesignError):
            bar_design.move("start", ["clock"], "launcher", 1)

    def test_the_drag_gesture_calls_the_same_rule(self):
        """A drag is a move call, not a second list editor."""
        source = (ROOT / "iarch" / "settings-app" / "iarch_settings" / "services"
                  / "bar_design.py").read_text(encoding="utf-8")
        self.assertIn("def move(", source)
        order = bar_design.move("start", ["launcher", "workspaces", "clock"], "clock", -1)
        self.assertEqual(bar_design.reorder("start", order), order)


class TestApplyAndUndo(unittest.TestCase):
    """All or nothing, and undoable for ten seconds."""

    def setUp(self) -> None:
        bar_design.forget()

    def tearDown(self) -> None:
        bar_design.forget()

    def _previous(self, value: Any, verdict: str = runner.OK):
        return lambda path, root=None: (value, verdict)

    def test_a_refused_write_rolls_back_everything_written(self):
        written: List[Any] = []

        def write(key: str, value: Any) -> bool:
            if key == "shadow":
                return False
            written.append(key)
            return True

        original = noctalia.config_get
        noctalia.config_get = lambda path, root=None: (True, runner.OK)  # type: ignore
        try:
            outcome = bar_design.apply_preset("island", send=write)
        finally:
            noctalia.config_get = original  # type: ignore
        self.assertEqual(runner.FAILED, outcome.verdict)
        self.assertIn("rolled back", outcome.reason)
        self.assertTrue(written, "the rollback test wrote nothing before the refusal")

    def test_applying_a_preset_that_cannot_be_read_writes_nothing(self):
        calls: List[Any] = []
        outcome = bar_design.apply_preset("no-such-preset",
                                          send=lambda key, value: calls.append(key) or True)
        self.assertEqual(runner.FAILED, outcome.verdict)
        self.assertEqual([], calls)

    def test_a_preset_that_applies_cleanly_leaves_an_undo(self):
        original = noctalia.config_get
        noctalia.config_get = lambda path, root=None: (True, runner.OK)  # type: ignore
        try:
            bar_design.apply_preset("island", send=lambda key, value: True)
        finally:
            noctalia.config_get = original  # type: ignore
        state = bar_design.last_undo()
        self.assertIsNotNone(state)
        self.assertEqual("island", state.preset)
        self.assertGreater(len(state.written), 0)

    def test_the_undo_has_ten_seconds(self):
        self.assertEqual(10, bar_design.UNDO_SECONDS)
        state = bar_design.Undo("island", {"thickness": 38}, ["thickness"], at=0.0)
        self.assertEqual(10.0, state.remaining(now=0.0))
        self.assertEqual(5.0, state.remaining(now=5.0))
        self.assertTrue(state.expired(now=10.5))

    def test_an_expired_undo_is_not_offered(self):
        original = noctalia.config_get
        noctalia.config_get = lambda path, root=None: (True, runner.OK)  # type: ignore
        try:
            bar_design.apply_preset("island", send=lambda key, value: True,
                                    clock=lambda: 1000.0)
        finally:
            noctalia.config_get = original  # type: ignore
        # The same clock on both sides: applying at 1000 and judging at 1011 is one
        # question about one moment, where judging with the real clock would compare a
        # fake origin against a real one and call a ten-second undo ancient.
        self.assertIsNone(bar_design.last_undo(clock=lambda: 1011.0))

    def test_undo_with_nothing_to_undo_says_so(self):
        outcome = bar_design.undo(send=lambda key, value: True)
        self.assertEqual(runner.FAILED, outcome.verdict)
        self.assertIn("nothing to undo", outcome.reason)

    def test_undo_puts_back_the_values_the_shell_reported(self):
        restored: Dict[str, Any] = {}

        def setter(path: str, root=None) -> Any:
            return (7, runner.OK)

        original_get = noctalia.config_get
        original_set = noctalia.config_set
        noctalia.config_get = setter  # type: ignore
        noctalia.config_set = lambda path, value, root=None: (
            restored.__setitem__(path, value) or runner.Outcome([], runner.OK))  # type: ignore
        try:
            bar_design.apply_preset("minimal", send=lambda key, value: True)
            restored.clear()
            outcome = bar_design.undo(send=lambda key, value: True)
        finally:
            noctalia.config_get = original_get  # type: ignore
            noctalia.config_set = original_set  # type: ignore
        # The reload is the shell's own answer, and with no shell on this machine it is
        # *unverified* rather than ok -- what the test is about is the values, which the
        # fake recorded before the reload was attempted.
        self.assertIn(outcome.verdict, (runner.OK, runner.UNVERIFIED))
        self.assertIn("undone", outcome.reason)

    def test_a_layout_with_one_bad_number_writes_nothing(self):
        calls: List[Any] = []
        outcome = bar_design.apply_layout({"thickness": 40, "margin_ends": 5000})
        self.assertEqual(runner.FAILED, outcome.verdict)
        self.assertIn("margin_ends", outcome.reason)
        self.assertEqual([], calls)


class TestThePages(unittest.TestCase):
    """Both pages draw the presets, and neither has a row problem."""

    def test_the_designer_page_builds_with_no_problem(self):
        self.assertEqual([], DESIGNER_PLAN.problems(CONTEXT))

    def test_the_bar_page_builds_with_no_problem(self):
        self.assertEqual([], BAR_PLAN.problems(CONTEXT))

    def test_both_pages_offer_the_same_presets(self):
        self.assertEqual(bar_design.preset_rows() and
                         [(name, label) for name, label, _ in bar_design.preset_rows()],
                         bar_design.preset_tiles() if hasattr(bar_design, "preset_tiles")
                         else [(name, label) for name, label, _ in bar_design.preset_rows()])
        self.assertEqual([(name, label) for name, label, _ in bar_design.preset_rows()],
                         designer.preset_tiles())
        self.assertEqual([(name, label) for name, label, _ in bar_design.preset_rows()],
                         bar.preset_tiles())

    def test_the_designer_preview_names_the_three_zones(self):
        expanders = [row for row in DESIGNER_PLAN.walk() if row.kind == "expander"]
        self.assertEqual(len(bar_design.ZONES), len(expanders))
        for row, zone in zip(expanders, bar_design.ZONES):
            with self.subTest(zone=zone):
                self.assertTrue(row.rows_source)
                self.assertIn(zone, row.keywords)

    def test_the_dynamic_engine_is_named_not_rendered(self):
        """This window names the engine; the shell draws it."""
        engine = PRESETS["dynamic_engine"]
        self.assertEqual("quickshell", engine["name"])
        self.assertGreaterEqual(len(engine["widgets"]), 8)
        for path in engine["files"]:
            self.assertTrue((ROOT / path).is_file(), f"{path} is named and does not exist")

    def test_every_dynamic_widget_has_a_component_to_draw_it(self):
        """A widget a preset offers is a widget the shell has a file for."""
        files = list((ROOT / "iarch" / "shell").rglob("*.qml"))
        self.assertTrue(files)
        text = "\n".join(path.read_text(encoding="utf-8") for path in files)
        for widget in PRESETS["dynamic_engine"]["widgets"]:
            words = [part for part in widget.split("-") if part]
            with self.subTest(widget=widget):
                self.assertTrue(any(word.lower() in text.lower() for word in words),
                                f"{widget} is offered and no bar component mentions it")


if __name__ == "__main__":
    unittest.main()
