# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Theme Studio actions stay on the validated theme/config-store paths."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = ROOT / "iarch" / "settings-app"
for path in (ROOT, SETTINGS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from iarch_settings.pages import build  # noqa: E402
from iarch_settings.pages import appearance  # noqa: E402
from iarch_settings.pages.plan import Context  # noqa: E402
from iarch_settings.services import runner  # noqa: E402


class ThemeStudioPlan(unittest.TestCase):
    def test_page_uses_custom_palette_cards_and_keeps_themepreset_reachable(self):
        plan = build("appearance", Context(root=ROOT, env={}, settings={}, store=None))
        studio = plan.groups[0]
        cards = studio.rows[0]
        self.assertEqual(("custom", "theme_studio"), (cards.kind, cards.drawn_by))
        self.assertEqual("theme.colour_preset", cards.setting)
        self.assertEqual("appearance.gallery_state", cards.source)

    def test_gallery_has_valid_named_swatches_and_a_default_without_writing(self):
        with patch.object(appearance, "document", return_value={}), \
                patch.object(appearance.config_store, "backups", return_value=[]):
            state = appearance.gallery_state()
        self.assertEqual("midnight-glass", state["current"])
        self.assertFalse(state["saved"])
        self.assertFalse(state["restore_available"])
        self.assertGreaterEqual(len(state["presets"]), 3)
        for preset in state["presets"]:
            self.assertTrue(preset["label"])
            self.assertTrue(preset["description"])
            self.assertTrue(preset["swatches"])
            self.assertTrue(all(color.startswith("#") for _name, color in preset["swatches"]))

    def test_unknown_preset_is_refused_before_invoking_theme_cli(self):
        with patch.object(appearance.themes, "apply_theme") as apply:
            result = appearance.apply_preset("../not-a-preset")
        self.assertEqual(runner.FAILED, result.verdict)
        apply.assert_not_called()

    def test_apply_uses_the_current_valid_intensity_and_existing_cli_service(self):
        expected = runner.Outcome(["iarch-theme"], runner.OK, reason="applied")
        with patch.object(appearance, "document", return_value={
                    "theme": {"intensity": "soft"}}), \
                patch.object(appearance.themes, "intensity_ids", return_value=["soft"]), \
                patch.object(appearance.paths, "config_dir", return_value=Path("/tmp/config")), \
                patch.object(appearance.themes, "apply_theme", return_value=expected) as apply:
            result = appearance.apply_preset("aurora")
        self.assertIs(expected, result)
        apply.assert_called_once_with("aurora", "soft", config_home=Path("/tmp/config"))

    def test_restore_uses_latest_validated_snapshot_and_reapplies_its_theme(self):
        snapshot = Path("/tmp/settings.previous.json")
        expected = runner.Outcome(["iarch-theme"], runner.OK, reason="applied")
        with patch.object(appearance.config_store, "backups", return_value=[snapshot]), \
                patch.object(appearance.config_store, "restore", return_value=(True, "restored")) as restore, \
                patch.object(appearance.config_store, "document", return_value={
                    "theme": {"colour_preset": "frosted-light", "intensity": "frosted"}}), \
                patch.object(appearance.themes, "intensity_ids", return_value=["frosted"]), \
                patch.object(appearance.paths, "config_dir", return_value=Path("/tmp/config")), \
                patch.object(appearance.themes, "apply_theme", return_value=expected) as apply:
            result = appearance.restore_previous()
        restore.assert_called_once_with(snapshot)
        apply.assert_called_once_with("frosted-light", "frosted", config_home=Path("/tmp/config"))
        self.assertEqual(runner.OK, result.verdict)
        self.assertIn("restored", result.reason)

    def test_restore_without_snapshot_does_not_write_or_run_theme(self):
        with patch.object(appearance.config_store, "backups", return_value=[]), \
                patch.object(appearance.config_store, "restore") as restore, \
                patch.object(appearance.themes, "apply_theme") as apply:
            result = appearance.restore_previous()
        self.assertEqual(runner.FAILED, result.verdict)
        restore.assert_not_called()
        apply.assert_not_called()

    def test_success_sound_is_optional_nonblocking_and_uses_fixed_argv(self):
        applied = runner.Outcome(["theme"], runner.OK, stdout="applied")
        with patch.object(appearance, "document", side_effect=[
                    {"theme": {"intensity": "frosted"}},
                    {"appearance": {"theme_apply_sound": True}}]), \
                patch.object(appearance.themes, "preset_ids", return_value=["aurora"]), \
                patch.object(appearance.themes, "preset", return_value={"default_intensity": "frosted"}), \
                patch.object(appearance.themes, "intensity_ids", return_value=["frosted"]), \
                patch.object(appearance.paths, "config_dir", return_value=Path("/tmp/config")), \
                patch.object(appearance.themes, "apply_theme", return_value=applied), \
                patch.object(Path, "is_file", return_value=True), \
                patch.object(appearance.runner, "which", return_value="/usr/bin/paplay"), \
                patch.object(appearance.runner, "run", return_value=runner.Outcome(
                    ["paplay"], runner.OK)) as play:
            result = appearance.apply_preset("aurora")
        self.assertEqual(runner.OK, result.verdict)
        play.assert_called_once_with("paplay", ["/usr/share/sounds/freedesktop/stereo/complete.oga"],
                                     timeout=5.0)

    def test_sound_failure_does_not_fail_an_applied_theme(self):
        applied = runner.Outcome(["theme"], runner.OK)
        with patch.object(appearance, "document", side_effect=[
                    {"theme": {"intensity": "frosted"}},
                    {"appearance": {"theme_apply_sound": True}}]), \
                patch.object(appearance.themes, "preset_ids", return_value=["aurora"]), \
                patch.object(appearance.themes, "preset", return_value={"default_intensity": "frosted"}), \
                patch.object(appearance.themes, "intensity_ids", return_value=["frosted"]), \
                patch.object(appearance.paths, "config_dir", return_value=Path("/tmp/config")), \
                patch.object(appearance.themes, "apply_theme", return_value=applied), \
                patch.object(Path, "is_file", return_value=True), \
                patch.object(appearance.runner, "which", return_value="/usr/bin/paplay"), \
                patch.object(appearance.runner, "run", return_value=runner.Outcome(
                    ["paplay"], runner.FAILED)):
            result = appearance.apply_preset("aurora")
        self.assertEqual(runner.OK, result.verdict)
        self.assertIn("sound could not play", result.reason)


if __name__ == "__main__":
    unittest.main()
