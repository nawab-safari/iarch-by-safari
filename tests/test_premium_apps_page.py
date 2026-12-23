# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The Apps and Terminals surface is a complete, searchable settings plan."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "iarch/settings-app"))
from iarch_settings.pages import build
from iarch_settings.pages.plan import default_context


class AppsPage(unittest.TestCase):
    def test_each_app_card_has_switch_status_preview_folder_and_confirmed_revert(self):
        context = default_context()
        plan = build("apps", context)
        self.assertEqual("Apps and Terminals", plan.title)
        self.assertEqual(10, len(plan.groups))
        self.assertEqual("Files — Thunar", plan.groups[-3].title)
        self.assertEqual("Shell Settings", plan.groups[-2].title)
        self.assertEqual("Terminal Settings", plan.groups[-1].title)
        self.assertEqual([], plan.problems(context))
        for app, group in zip(("fish", "prompt", "kitty", "thunar", "bar", "dock", "wallpaper"), plan.groups):
            with self.subTest(app=app):
                self.assertEqual(f"look_apps.{app}", group.rows[0].setting)
                self.assertEqual(f"look_apps.status_{app}", group.rows[1].source)
                self.assertEqual(f"look_apps.preview_{app}", group.rows[2].action)
                self.assertEqual(f"look_apps.open_folder_{app}", group.rows[3].action)
                revert = group.rows[4]
                self.assertEqual(f"look_apps.revert_{app}", revert.action)
                self.assertTrue(revert.risky)
                self.assertTrue(revert.confirm)


if __name__ == "__main__":
    unittest.main()
