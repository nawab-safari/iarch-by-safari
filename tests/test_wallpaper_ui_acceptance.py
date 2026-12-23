# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Settings UI acceptance checks for wallpaper controls and theme selection guardrails."""
from __future__ import annotations
import sys
import unittest
from pathlib import Path
from unittest import mock
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"iarch/settings-app")]
from iarch_settings.pages import appearance, files
from iarch_settings.pages.plan import Context
from iarch_settings.services import themes

class WallpaperUiAcceptance(unittest.TestCase):
    def test_livewall_page_exposes_manual_apply_schedule_and_reversible_timer(self):
        plan=files.build(Context())
        rows={row.title:row for group in plan.groups for row in group.rows}
        self.assertIn("Apply verified library image", rows)
        self.assertIn("Apply current time-of-day schedule", rows)
        self.assertIn("Enable automatic time-of-day schedule", rows)
        self.assertIn("Enable automatic wallpaper slideshow", rows)
        self.assertIn("Disable automatic wallpaper schedule", rows)
        self.assertEqual("files.enable_wallpaper_schedule",rows["Enable automatic time-of-day schedule"].action)
        self.assertEqual("files.disable_wallpaper_schedule",rows["Disable automatic wallpaper schedule"].action)

    def test_theme_choice_catalogue_never_offers_unready_dynamic_packs(self):
        catalogue={"classic":[{"id":"classic-a","name":"Classic A","status":"planned"}],
                   "dynamic":[{"id":"ready","name":"Ready","status":"done"},
                              {"id":"planned","name":"Planned","status":"planned"}]}
        with mock.patch("iarch.cli.theme_packs.catalogue",return_value=catalogue):
            choices=themes.session_theme_choices()
        ids=[item[0] for item in choices]
        self.assertIn("classic-a",ids)
        self.assertIn("ready",ids)
        self.assertNotIn("planned",ids)

    def test_appearance_page_retains_classic_dynamic_and_wallpaper_status_surfaces(self):
        plan=appearance.build(Context())
        labels={row.title for group in plan.groups for row in group.rows}
        self.assertIn("Session theme",labels)
        self.assertIn("Current wallpaper",labels)
        self.assertIn("Current wallpaper",labels)
        self.assertIn("Why they are not controls here",labels)

if __name__=="__main__": unittest.main()
