# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The sidebar groups every destination once without creating a parallel registry."""
from __future__ import annotations

import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = ROOT / "iarch" / "settings-app"


class NavigationGroups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import sys
        for path in (ROOT, SETTINGS):
            if str(path) not in sys.path:
                sys.path.insert(0, str(path))
        from iarch_settings.pages import PAGE_IDS
        from iarch_settings.widgets.window import navigation_groups
        cls.page_ids = PAGE_IDS
        cls.groups = navigation_groups()

    def test_group_partition_contains_every_registry_page_once(self):
        grouped = [page.id for _title, pages in self.groups for page in pages]
        self.assertEqual(list(self.page_ids), sorted(grouped, key=list(self.page_ids).index))
        self.assertEqual(len(grouped), len(set(grouped)))

    def test_navigation_has_the_named_scannable_sections(self):
        self.assertEqual(
            [title for title, _pages in self.groups],
            ["Overview", "Appearance", "Devices", "Apps", "System"],
        )
        self.assertEqual(len(self.page_ids), 19)

    def test_capture_dry_run_derives_pages_and_ignores_stale_wayland_env(self):
        env = dict(os.environ)
        env.pop("DISPLAY", None)
        env["WAYLAND_DISPLAY"] = "wayland-does-not-exist"
        completed = subprocess.run(
            [str(ROOT / "tools" / "capture_ui.sh"), "--dry-run"],
            cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout)
        self.assertIn("stale WAYLAND_DISPLAY/DISPLAY values are ignored", completed.stdout)
        for page_id in self.page_ids:
            self.assertIn(page_id, completed.stdout)

    def test_capture_rejects_page_ids_not_in_the_registry(self):
        env = dict(os.environ)
        env.pop("DISPLAY", None)
        env.pop("WAYLAND_DISPLAY", None)
        completed = subprocess.run(
            [str(ROOT / "tools" / "capture_ui.sh"), "--page", "not-a-page", "--dry-run"],
            cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, check=False,
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("unknown page id: not-a-page", completed.stdout)


if __name__ == "__main__":
    unittest.main()
