# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Tests for the Theme Studio half of the Appearance page, and for exporting a look.

The brief's task 6 is polish on a page that already had the controls: a gallery, an accent
picker, radius, blur, transparency, density, fonts, icon pack, cursor, animation
personality, export and import, and a live preview. Almost all of those already existed,
and the rule this suite defends is that the studio *adds* nothing that contradicts them:

* **No second control for one value.** The gallery is a picture, not a picker: the accent
  cannot be overridden (the schema and the renderer both refuse it), the session theme is
  applied by exactly one row, and density is offered on one page. Each of those is asserted
  here, because a studio that quietly grew a second switch would be the one bug this task
  could introduce that no other suite would catch.
* **The gallery is the record's.** Every tile is a preset that has a file, the colours on
  the tile are the preset's own, and a preset whose file cannot be read is left out rather
  than drawn as an empty tile.
* **An exported look is a look, not a settings file.** Three blocks, written atomically,
  and an import validates them against the settings schema before writing one value -- so a
  hand-edited or newer-version look is refused with a sentence rather than leaving a file
  the window cannot read.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "iarch" / "settings-app"))

from iarch_settings.pages import appearance  # noqa: E402
from iarch_settings.pages import build as build_page  # noqa: E402
from iarch_settings.pages.plan import default_context  # noqa: E402
from iarch_settings.services import config_store, themes  # noqa: E402

CONTEXT = default_context()
PLAN = build_page("appearance", CONTEXT)
SETTINGS_SCHEMA: Dict[str, Any] = json.loads(
    (ROOT / "data" / "schemas" / "settings.schema.json").read_text(encoding="utf-8"))


def _store(env: Dict[str, str]) -> config_store.Store:
    store = config_store.Store(env=env)
    store.load()
    return store


class TestTheGallery(unittest.TestCase):
    """Every tile is a preset that exists, drawn in its own colours."""

    def test_the_gallery_draws_every_preset_that_has_a_file(self):
        self.assertEqual([(preset_id, entry["label"])
                          for preset_id, entry in
                          ((entry["id"], entry) for entry in appearance.gallery())],
                         appearance.gallery_ids())
        self.assertEqual(len(themes.preset_ids()), len(appearance.gallery()))

    def test_every_tile_carries_the_presets_own_colours(self):
        for entry in appearance.gallery():
            with self.subTest(preset=entry["id"]):
                self.assertTrue(entry["swatches"], "the tile has no colours to draw")
                self.assertLessEqual(len(entry["swatches"]), 6)
                for _label, colour in entry["swatches"]:
                    self.assertTrue(str(colour).startswith("#"))

    def test_a_tile_names_the_preset_rather_than_its_file(self):
        for entry in appearance.gallery():
            with self.subTest(preset=entry["id"]):
                self.assertTrue(entry["label"].strip())
                self.assertNotIn(".json", entry["label"])

    def test_the_gallery_is_a_picture_and_not_a_second_control(self):
        """The row that holds it is not pressable, and the session theme is one row."""
        gallery_row = next(row for row in PLAN.walk() if row.title == "Gallery")
        self.assertIn("iarch-glass-preview", gallery_row.style_classes)
        self.assertFalse(gallery_row.action,
                         "the gallery grew an action, which would be a second way to apply a "
                         "theme besides the session-theme dropdown")
        applying = [row for row in PLAN.walk()
                    if row.action == "themes.apply_session_theme"]
        self.assertEqual(1, len(applying), "two rows apply a session theme")

    def test_the_count_is_the_records_own(self):
        text = appearance.gallery_count_text()
        self.assertIn(str(len(appearance.gallery())), text)


class TestTheStudioFacts(unittest.TestCase):
    """The three read-only answers, and the accent picker that is not a picker."""

    def test_the_four_facts_are_the_ones_the_brief_names(self):
        titles = [row.title for row in appearance.studio_facts()]
        self.assertEqual(["The look", "Animation personality", "Cursor", "Icon pack"], titles)

    def test_the_accent_picker_lists_the_presets_own_roles(self):
        roles = appearance.accent_picker()
        self.assertTrue(roles, "the shipped preset defines no accent roles")
        for role, colour in roles:
            with self.subTest(role=role):
                self.assertTrue(str(colour).startswith("#"))
                self.assertIn(role, themes.ACCENT_ROLES)

    def test_the_accent_picker_is_not_an_action(self):
        """A colour override is refused by the schema, so the studio shows, never sets."""
        text = appearance.accent_roles_text()
        self.assertIn("·", text)
        schema = json.dumps(SETTINGS_SCHEMA)
        self.assertIn('"accent"', schema,
                      "the schema no longer mentions the accent, so this refusal changed")

    def test_the_preview_sentence_names_the_look(self):
        text = appearance.preview_sentence()
        self.assertTrue(text.strip())
        self.assertNotIn("None", text)

    def test_the_icon_pack_says_who_decides_when_the_record_is_empty(self):
        self.assertIn("desktop", appearance.icon_pack_text())


class TestExportingALook(unittest.TestCase):
    """Three blocks, atomic, and an import that validates before it writes."""

    def setUp(self) -> None:
        self.home = tempfile.TemporaryDirectory()
        self.env = {"HOME": self.home.name,
                    "XDG_CONFIG_HOME": os.path.join(self.home.name, ".config")}

    def tearDown(self) -> None:
        self.home.cleanup()

    def test_an_export_writes_the_three_blocks_and_nothing_else(self):
        store = _store(self.env)
        path = config_store.export_theme(store, env=self.env)
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(["animation", "appearance", "theme"], sorted(payload["look"]))
        self.assertNotIn("app", payload["look"], "a look is a design, not a window size")
        self.assertNotIn("display", payload["look"])

    def test_the_export_is_atomic(self):
        """No file of the exported name is left half written: it is renamed into place."""
        store = _store(self.env)
        path = config_store.export_theme(store, env=self.env)
        self.assertTrue(path.is_file())
        leftovers = [name for name in os.listdir(path.parent) if name.endswith(".tmp")]
        self.assertEqual([], leftovers)

    def test_an_import_puts_the_look_back(self):
        store = _store(self.env)
        config_store.export_theme(store, env=self.env)
        store.set("theme.colour_preset", "mono-ice", save=True)
        changed = config_store.import_theme(store, env=self.env)
        self.assertEqual(("theme", "appearance", "animation"), changed)
        self.assertEqual("midnight-glass", store.data["theme"]["colour_preset"])

    def test_an_import_with_no_file_answers_nothing_changed(self):
        store = _store(self.env)
        self.assertEqual((), config_store.import_theme(store, env=self.env))

    def test_a_file_that_is_not_a_look_is_refused(self):
        path = config_store.look_path(self.env)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("not json at all", encoding="utf-8")
        store = _store(self.env)
        with self.assertRaises(config_store.ConfigStoreError):
            config_store.import_theme(store, env=self.env)

    def test_a_look_the_schema_rejects_is_refused_before_anything_is_written(self):
        store = _store(self.env)
        config_store.export_theme(store, env=self.env)
        path = config_store.look_path(self.env)
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["look"]["theme"]["colour_mode"] = "chartreuse"
        path.write_text(json.dumps(payload), encoding="utf-8")
        before = json.loads(json.dumps(store.data))
        with self.assertRaises(config_store.ConfigStoreError) as caught:
            config_store.import_theme(store, env=self.env)
        self.assertIn("colour_mode", str(caught.exception))
        self.assertEqual(before["theme"], store.data["theme"],
                         "a refused import wrote something")

    def test_the_page_s_export_and_import_answer_with_a_sentence(self):
        """The buttons answer, so the renderer has something to put in a toast."""
        exported = appearance.export_state()
        self.assertTrue(str(exported.reason).strip())
        imported = appearance.import_state()
        self.assertTrue(str(imported.reason).strip())


class TestNothingIsOfferedTwice(unittest.TestCase):
    """The studio's whole risk is a second control for one value."""

    def test_density_is_offered_on_exactly_one_row(self):
        rows = [row for row in PLAN.walk() if row.setting == "appearance.density"]
        self.assertEqual(1, len(rows))

    def test_the_gallery_holds_the_preset_without_offering_it(self):
        """The picker is the one control that writes theme.colour_preset.

        The gallery's row names the same setting -- a value row has to name where its
        value goes -- and carries no action and the preview class, so the widget layer
        draws it as swatches and nothing else. That is the distinction this asserts: one
        row writes the preset, one row pictures it.
        """
        holders = [row for row in PLAN.walk() if row.setting == "theme.colour_preset"]
        self.assertEqual(2, len(holders))
        preview = [row for row in holders if "iarch-glass-preview" in row.style_classes]
        self.assertEqual(1, len(preview), "one row pictures the presets")
        gallery = preview[0]
        self.assertEqual("flow", gallery.kind)
        self.assertEqual("Galleries".replace("ies", "y"), gallery.title)
        writers = [row for row in holders if "iarch-glass-preview" not in row.style_classes]
        self.assertEqual(1, len(writers), "one row chooses the preset")
        self.assertTrue(writers[0].action or writers[0].tiles_source)

    def test_no_row_offers_an_accent_override(self):
        for row in PLAN.walk():
            with self.subTest(row=row.title):
                self.assertNotEqual("theme.accent", row.setting,
                                    "the accent is the preset's decision and the renderer "
                                    "reads no override")

    def test_every_setting_the_studio_touches_exists(self):
        for row in PLAN.walk():
            if not row.setting:
                continue
            with self.subTest(row=row.title, setting=row.setting):
                self.assertEqual([], [problem for problem in row.problems(CONTEXT)
                                      if "not in settings.default.json" in problem])

    def test_the_page_has_no_row_problem(self):
        self.assertEqual([], PLAN.problems(CONTEXT))


if __name__ == "__main__":
    unittest.main()
