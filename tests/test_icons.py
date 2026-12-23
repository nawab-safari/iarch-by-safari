#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Tests for ``data/design/ui-icons.json`` and the icon set in ``assets/icons``.

An icon that is named and not on disk is a missing-image square in a sidebar, and the
person looking at it has no way to report what is wrong. So the set is checked in both
directions and at three levels:

* **The record and the files.** ``tools/vendor_icons.py --check`` is run as a
  subprocess, which is the same command CI runs: every icon the record describes has
  both a symbolic and a full-colour file, every file is byte for byte what the record
  renders, and a file nobody described fails too.
* **The record and the schema.** ``data/schemas/ui-icons.schema.json`` validates the
  document, so a shape key the renderer does not read is refused before the renderer
  has to.
* **The record and every other record that names an icon.** This is the direction the
  brief asks for and the one that matters most: every icon name in
  ``data/design/adwaita.json`` (the record a page plan is checked against) resolves from
  either the vendored set or Adwaita itself, every name in a page plan resolves, every
  name in ``data/design/adwaita.json``'s alias map points at an icon the set has, and
  the old placeholder that stood in for the GitHub row is gone.

The point of the alias map is worth stating, because it is what makes the set a *drop-in*
rather than a rewrite: the application asks for ``user-home-symbolic`` and gets
``iarch-user-home-symbolic.svg``, which draws the same house as ``iarch-home-symbolic``.
A search path at the front of ``Gtk.IconTheme`` is the whole mechanism, so no call site
has to change to gain the set.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from typing import Any, Dict, List, Set

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "iarch" / "settings-app"))
sys.path.insert(0, str(ROOT / "tools"))

import vendor_icons  # noqa: E402
from iarch_settings import pages as registry  # noqa: E402
from iarch_settings.pages import plan as plan_module  # noqa: E402
from iarch_settings.services import contacts  # noqa: E402

ICONS = json.loads((ROOT / "data" / "design" / "ui-icons.json").read_text(encoding="utf-8"))
ADWAITA = json.loads((ROOT / "data" / "design" / "adwaita.json").read_text(encoding="utf-8"))
CONTACTS = json.loads((ROOT / "data" / "contacts.default.json").read_text(encoding="utf-8"))
ICON_DIR = ROOT / "assets" / "icons"
CONTEXT = plan_module.default_context()
PLANS = {page_id: registry.build(page_id, CONTEXT) for page_id in registry.PAGE_IDS}


def vendored_names() -> Set[str]:
    """Every file in ``assets/icons`` as a name ``Gtk.IconTheme`` would answer."""
    return {path.stem for path in ICON_DIR.glob("*.svg")}


def record_names() -> Set[str]:
    """Every name the icon record defines, in both renderings."""
    found: Set[str] = set()
    for name in ICONS["icons"]:
        found.add(f"{vendor_icons.PREFIX}{name}{vendor_icons.SUFFIX}")
        found.add(f"{vendor_icons.PREFIX}{name}")
    for alias in ICONS["alias_of_adwaita"]:
        found.add(alias)
        found.add(alias.replace("-symbolic", ""))
    return found


def record_name_for(path_or_stem: str) -> str:
    """``iarch-home-symbolic.svg`` as the record key ``home``, or the stem itself."""
    stem = path_or_stem[:-4] if path_or_stem.endswith(".svg") else path_or_stem
    if stem.startswith(vendor_icons.PREFIX):
        stem = stem[len(vendor_icons.PREFIX):]
    if stem.endswith(vendor_icons.SUFFIX):
        stem = stem[:-len(vendor_icons.SUFFIX)]
    return stem


class TestTheRecordAndTheFilesAgree(unittest.TestCase):
    """``tools/vendor_icons.py --check``, run the way CI runs it."""

    def test_the_check_passes(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "vendor_icons.py"), "--check"],
            capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(0, result.returncode,
                         "assets/icons and the icon record disagree:\n"
                         + (result.stderr or result.stdout))

    def test_the_record_itself_has_no_problem(self):
        self.assertEqual([], vendor_icons.record_problems(ICONS))

    def test_every_icon_has_a_symbolic_and_a_full_colour_file(self):
        for name in ICONS["icons"]:
            with self.subTest(icon=name):
                self.assertTrue((ICON_DIR / f"iarch-{name}-symbolic.svg").is_file())
                self.assertTrue((ICON_DIR / f"iarch-{name}.svg").is_file())

    def test_every_file_is_well_formed_xml(self):
        for path in sorted(ICON_DIR.glob("iarch-*.svg")):
            with self.subTest(file=path.name):
                tree = ElementTree.parse(path)
                self.assertEqual("svg", tree.getroot().tag.split("}")[-1])

    def test_a_symbolic_file_has_no_colour_of_its_own(self):
        """A symbolic icon is recoloured by the widget, so it must not hard-code one."""
        for path in sorted(ICON_DIR.glob("iarch-*-symbolic.svg")):
            with self.subTest(file=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertIn('stroke="currentColor"', text,
                              "a symbolic icon strokes currentColor or it cannot follow "
                              "the theme")
                self.assertNotRegex(text, r'(?<!currentColor)"#[0-9a-fA-F]{3,8}"',
                                    "a symbolic icon carries a colour literal")

    def test_the_prefix_is_the_one_the_loader_looks_for(self):
        self.assertEqual("iarch-", vendor_icons.PREFIX)
        self.assertEqual("-symbolic", vendor_icons.SUFFIX)

    def test_no_file_is_empty_or_enormous(self):
        for path in sorted(ICON_DIR.glob("iarch-*.svg")):
            with self.subTest(file=path.name):
                size = path.stat().st_size
                self.assertGreater(size, 80, "an empty SVG draws nothing")
                self.assertLess(size, 4096, "an icon past 4 KB is a picture, not a glyph")

    def test_there_are_no_orphan_files(self):
        described = record_names()
        on_disk = vendored_names()
        orphans = sorted(on_disk - described)
        self.assertEqual([], orphans,
                         "these files are in assets/icons and no record describes them, "
                         "so nobody knows what they are for")


class TestTheRecordValidates(unittest.TestCase):
    """The schema is the closed list of shapes a renderer may draw."""

    def test_the_document_matches_its_schema(self):
        try:
            import jsonschema  # type: ignore
        except ImportError:
            self.skipTest("jsonschema not installed; CI validates with the library")
        schema = json.loads((ROOT / "data" / "schemas" / "ui-icons.schema.json")
                            .read_text(encoding="utf-8"))
        jsonschema.validate(ICONS, schema)

    def test_every_icon_names_its_upstream_and_its_licence(self):
        for name, body in ICONS["icons"].items():
            with self.subTest(icon=name):
                self.assertIn(body["license"], ICONS["licences"])
                self.assertTrue(body["upstream"].startswith("https://github.com/"))
                self.assertTrue(body["source"])
                self.assertTrue(body["used_for"].strip(),
                                "an icon with no stated use is an icon nobody can remove")

    def test_the_geometry_stays_inside_its_box(self):
        """A shape outside 0–24 is clipped, which is a line through the row's label."""
        for name, body in ICONS["icons"].items():
            for shape in body["shapes"]:
                with self.subTest(icon=name):
                    self.assertEqual([], vendor_icons.shape_problems(shape))

    def test_a_path_carries_nothing_but_path_data(self):
        for name, body in ICONS["icons"].items():
            for shape in body["shapes"]:
                if shape["kind"] != "path":
                    continue
                stray = {character for character in shape["d"]
                         if character not in vendor_icons.PATH_ALPHABET}
                with self.subTest(icon=name):
                    self.assertEqual(set(), stray)

    def test_no_shape_carries_an_event_handler_or_a_style(self):
        """The record is data; a shape may not smuggle behaviour into the file."""
        forbidden = re.compile(r"(on[a-z]+\s*=|style\s*=|href\s*=|xlink)", re.I)
        for path in sorted(ICON_DIR.glob("iarch-*.svg")):
            with self.subTest(file=path.name):
                self.assertIsNone(forbidden.search(path.read_text(encoding="utf-8")))

    def test_the_two_renderings_differ_only_in_their_head(self):
        for name in ICONS["icons"]:
            with self.subTest(icon=name):
                symbolic = (ICON_DIR / f"iarch-{name}-symbolic.svg").read_text(encoding="utf-8")
                full = (ICON_DIR / f"iarch-{name}.svg").read_text(encoding="utf-8")
                self.assertEqual(symbolic.splitlines()[1:], full.splitlines()[1:],
                                 "the two renderings of one icon must draw the same shape")


class TestEveryNameInEveryRecordResolves(unittest.TestCase):
    """The direction the brief asks for: no recorded icon name is missing."""

    def test_every_icon_name_in_the_adwaita_record_is_vendored_or_in_the_theme(self):
        keys = set(ICONS["icons"])
        aliases = set(ICONS["alias_of_adwaita"])
        for name in ADWAITA["icons"]["names"]:
            with self.subTest(icon=name):
                resolved = (name in aliases
                            or f"iarch-{name}-symbolic" in vendored_names())
                self.assertTrue(
                    resolved,
                    f"{name} is named in data/design/adwaita.json and the vendored set "
                    f"neither draws it nor aliases it, so it resolves only if the "
                    f"fallback theme happens to have it -- and the record's own note says "
                    f"a name the theme lacks is a missing-image square")

    def test_every_page_plan_icon_is_vendored(self):
        for page_id, built in PLANS.items():
            icons = {built.icon}
            for row in built.walk():
                if row.icon:
                    icons.add(row.icon)
            for banner in built.banners:
                if banner.icon:
                    icons.add(banner.icon)
            for group in built.groups:
                if group.icon:
                    icons.add(group.icon)
            for name in icons:
                with self.subTest(page=page_id, icon=name):
                    self.assertIn(name, vendored_names(),
                                  f"{page_id} draws {name}, which the vendored set does "
                                  f"not define")

    def test_every_sidebar_icon_is_vendored(self):
        for spec in registry.PAGES:
            with self.subTest(page=spec.id):
                self.assertIn(spec.icon, vendored_names())

    def test_every_contact_row_icon_is_vendored(self):
        for row in CONTACTS["rows"]:
            with self.subTest(row=row["label"]):
                self.assertIn(row["icon"], vendored_names(),
                              f"the {row['label']} row asks for {row['icon']}, which is not "
                              f"in the set")

    def test_every_alias_points_at_an_icon_the_record_has(self):
        for alias, body in ICONS["alias_of_adwaita"].items():
            with self.subTest(alias=alias):
                self.assertIn(body["icon"], ICONS["icons"])
                self.assertTrue(body["why"].strip())

    def test_every_alias_file_is_on_disk_under_the_adwaita_name(self):
        """The mechanism: the old name resolves from the search path with no call change."""
        for alias in ICONS["alias_of_adwaita"]:
            with self.subTest(alias=alias):
                self.assertTrue((ICON_DIR / f"{alias}.svg").is_file(),
                                f"{alias}.svg is the name the application asks for, so it "
                                f"has to be a file even though the icon is iarch-*")

    def test_the_github_placeholders_are_gone(self):
        """The row used a text-editor icon. Its record now names a brand mark."""
        github = next(row for row in CONTACTS["rows"] if row["kind"] == "github")
        self.assertNotEqual("accessories-text-editor-symbolic", github["icon"],
                            "the GitHub row still draws the placeholder")
        self.assertIn("github", ICONS["icons"])
        self.assertIn("github", github["icon"])

    def test_every_alias_target_is_drawn_by_the_two_files_it_claims(self):
        for alias, body in ICONS["alias_of_adwaita"].items():
            with self.subTest(alias=alias):
                alias_symbolic = (ICON_DIR / f"{alias}.svg").read_text(encoding="utf-8")
                target = (ICON_DIR / f"iarch-{body['icon']}-symbolic.svg").read_text(encoding="utf-8")
                self.assertEqual(target.splitlines()[1:], alias_symbolic.splitlines()[1:],
                                 f"{alias}.svg does not draw {body['icon']}")


class TestTheSetIsComplete(unittest.TestCase):
    """What the redesign needs the set to cover."""

    REQUIRED = {
        "page": ["home", "swatch-book", "layers", "timer", "type", "panel-top",
                 "panels-top-left", "monitor", "volume-2", "keyboard", "rocket",
                 "battery-charging", "puzzle", "archive", "layout-dashboard", "gallery",
                 "info", "settings", "folder-open"],
        "action": ["copy", "external-link", "undo-2", "redo-2", "refresh-cw", "save",
                   "download", "upload", "link", "plus", "minus", "x", "ellipsis"],
        "state": ["check", "circle-check", "circle-exclamation-point",
                  "triangle-exclamation-point", "circle-question-mark", "loader-circle",
                  "lock", "eye-off"],
        "home": ["app-window", "layout-grid", "chart-line", "activity", "cpu",
                 "memory-stick", "hard-drive", "wifi", "clock-3", "bell-dot"],
        "about": ["user-round", "github", "code", "book-open", "receipt-text", "package",
                  "gift", "heart", "mail"],
        "bar": ["grip-vertical", "arrow-up", "arrow-down", "scan-eye", "monitor-smartphone",
                "rows-3", "calendar-days"],
    }

    def test_each_category_the_redesign_needs_is_present(self):
        for category, names in self.REQUIRED.items():
            for name in names:
                with self.subTest(category=category, icon=name):
                    self.assertIn(name, ICONS["icons"],
                                  f"the {category} surface draws {name}, which the set does "
                                  f"not draw")

    def test_the_page_icons_are_the_eighteen_the_redesign_names(self):
        names = self.REQUIRED["page"]
        self.assertEqual(len(registry.PAGES), len(names))
        for name in names:
            with self.subTest(icon=name):
                self.assertIn(name, ICONS["icons"])


if __name__ == "__main__":
    unittest.main()
