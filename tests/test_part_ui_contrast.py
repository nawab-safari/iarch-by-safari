# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Tests for the contrast checklist in ``docs/UI-REVIEW.md``, at the preset files.

``data/design/ui-tokens.json`` states the thresholds (4.5 for body, 3.0 for large text and
for a control's edge) and names the pairs that owe one. That record cannot check itself:
a *pair* there is a pair of named libadwaita colours, and the colours only exist once a
preset resolves them. So this module is the other half -- it runs the same arithmetic over
every preset file the application ships and asserts the pairs the record names, which means
a preset that dims its surface text is a failing test rather than a report from a person.

The arithmetic is ``iarch/cli/contrast_check.py``'s own, imported rather than copied, because
the accent picker refuses an unreadable accent by running that tool, and a widget that
computed contrast a second way could disagree with the gate it is warning about.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "iarch" / "settings-app"))

from iarch_settings.services import themes  # noqa: E402

UI: Dict[str, Any] = json.loads(
    (ROOT / "data" / "design" / "ui-tokens.json").read_text(encoding="utf-8"))


def _contrast_module() -> Any:
    """``iarch/cli/contrast_check.py``, imported by path: it is a script, not a module."""
    path = ROOT / "iarch" / "cli" / "contrast_check.py"
    spec = importlib.util.spec_from_file_location("iarch_contrast_check", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


CONTRAST = _contrast_module()


def _presets() -> List[str]:
    return list(themes.preset_ids())


class TestEveryPresetPassesThePairsTheRecordNames(unittest.TestCase):
    """One subtest per preset, per pair: the failure names the file and the pair."""

    def test_every_pair_the_record_names_passes_on_every_preset(self):
        for preset_id in _presets():
            with self.subTest(preset=preset_id):
                colours = themes.thumbnail(preset_id)["colours"]
                for pair in UI["colour_pairs"]:
                    foreground = colours.get(pair["foreground"])
                    background = colours.get(pair["background"])
                    if not foreground or not background:
                        self.skipTest(f"{pair['where']}: the preset does not name both ends")
                    ratio = CONTRAST.contrast_ratio(str(foreground), str(background))
                    minimum = float(UI["contrast"][pair["minimum"]])
                    self.assertGreaterEqual(
                        ratio, minimum,
                        f"{preset_id}: {pair['where']} is {ratio:.2f}:1, below the record's "
                        f"{minimum:g}:1 for {pair['minimum']}")

    def test_the_body_text_pair_is_the_one_a_reader_would_notice(self):
        for preset_id in _presets():
            with self.subTest(preset=preset_id):
                colours = themes.thumbnail(preset_id)["colours"]
                ratio = CONTRAST.contrast_ratio(colours["on_surface"], colours["surface"])
                self.assertGreaterEqual(ratio, 4.5)

    def test_a_control_s_edge_owes_three_to_one(self):
        for preset_id in _presets():
            with self.subTest(preset=preset_id):
                colours = themes.thumbnail(preset_id)["colours"]
                ratio = CONTRAST.contrast_ratio(colours["outline"], colours["surface"])
                self.assertGreaterEqual(ratio, 3.0)

    def test_the_accent_in_the_preset_is_readable_as_text_on_its_own_surface(self):
        """The accent is used for a link and for a selected row's label."""
        for preset_id in _presets():
            with self.subTest(preset=preset_id):
                thumbnail = themes.thumbnail(preset_id)
                accent = thumbnail["accent"]["primary"]
                ratio = CONTRAST.contrast_ratio(accent, thumbnail["colours"]["surface"])
                self.assertGreaterEqual(ratio, 3.0,
                                        f"{preset_id}: the accent is {ratio:.2f}:1 on the "
                                        f"surface, so a link in it is hard to read")


class TestTheChecklistNamesRealArtefacts(unittest.TestCase):
    """The document's proofs are files and test names that exist."""

    def setUp(self) -> None:
        self.review = (ROOT / "docs" / "UI-REVIEW.md").read_text(encoding="utf-8")

    def test_the_review_document_exists_and_says_what_it_cannot_check(self):
        self.assertIn("What was not reached", self.review)
        self.assertIn("tools/capture_ui.sh", self.review)
        self.assertIn("4.5:1", self.review)

    def test_every_test_file_the_document_names_exists(self):
        import re  # noqa: PLC0415 - only while reading the document

        named = set(re.findall(r"tests/(test_[a-z0-9_]+\.py)", self.review))
        self.assertTrue(named, "the checklist names no test file, so none of its proofs do")
        for name in sorted(named):
            with self.subTest(test_file=name):
                self.assertTrue((ROOT / "tests" / name).is_file(),
                                f"docs/UI-REVIEW.md cites tests/{name}, which does not exist")

    def test_the_capture_script_the_document_names_is_executable(self):
        script = ROOT / "tools" / "capture_ui.sh"
        self.assertTrue(script.is_file())
        self.assertTrue(script.stat().st_mode & 0o100, "the capture script is not executable")
        body = script.read_text(encoding="utf-8")
        for strategy in ("session", "nested", "xvfb", "manual"):
            with self.subTest(strategy=strategy):
                self.assertIn(strategy, body)

    def test_the_six_subjects_the_brief_names_are_the_six_sections(self):
        for heading in ("## 1. Spacing", "## 2. Contrast", "## 3. Focus rings",
                        "## 4. Keyboard", "## 5. Right to left", "## 6. HiDPI"):
            with self.subTest(heading=heading):
                self.assertIn(heading, self.review)

    def test_the_capture_output_is_ignored_rather_than_committed(self):
        ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("docs/ui-shots/", ignored,
                      "a screenshot of one machine would be committed as if it were a record")


if __name__ == "__main__":
    unittest.main()
