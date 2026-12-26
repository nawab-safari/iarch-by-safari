# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Plan data is validated, safe to read, and no longer carries app-install menus."""
from __future__ import annotations
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TEXT=(ROOT/"install.sh").read_text()

def shell_functions():
    a=TEXT.index("plan_validate() {")
    b=TEXT.index("plan_apply_overrides() {",a)
    return TEXT[a:b]

class PlanContract(unittest.TestCase):
    def run_plan(self, plan):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"plan.json"; path.write_text(json.dumps(plan))
            script=f'''#!/usr/bin/env bash
set -euo pipefail
REPO_DIR={str(ROOT)!r}
PLAN_PRESETS="recommended minimal custom preflight"
PLAN_SESSIONS="classic dynamic legacy all"
PLAN_ENGINES="classic dynamic"
PLAN_THEMES="ember gold-noir violet-dusk forest-mist mauve-eclipse crimson-flow midnight-glass frosted-light aurora crimson-plasma tokyo-night-glass mono-ice"
SESSION_MODE=classic; SESSION_EXPLICIT=0; DEFAULT_ENGINE=classic; ENGINE_EXPLICIT=0
THEME_SELECTION=all; THEMES_EXPLICIT=0
{shell_functions()}
plan_read {str(path)!r}
printf 'preset=%s session=%s engine=%s themes=%s\\n' "$PLAN_PRESET" "$PLAN_SESSION" "$PLAN_ENGINE" "${{PLAN_THEMES_SELECTED[*]}}"
'''
            return subprocess.run(["bash","-c",script],text=True,capture_output=True,timeout=10)

    def test_old_plan_keys_are_ignored_and_current_selections_are_loaded(self):
        result=self.run_plan({"version":1,"preset":"custom","session":"dynamic","engine":"dynamic",
                              "sessions":["dynamic"],"themes":["ember"],"browser":"brave",
                              "gaming":["steam"],"printer":True,"audio":"dolby","optional_all":True})
        self.assertEqual(0,result.returncode,result.stderr)
        self.assertIn("deprecated third-party software plan choices were ignored",result.stderr)
        self.assertIn("preset=custom session=dynamic engine=dynamic themes=ember",result.stdout)
        self.assertNotIn("PLAN_BROWSER",result.stdout)

    def test_plan_strings_are_data_not_shell(self):
        marker="/tmp/iarch-plan-injection-marker"
        Path(marker).unlink(missing_ok=True)
        result=self.run_plan({"version":1,"preset":"recommended","session":"classic","engine":"classic",
                              "themes":["ember"],"made_by":f"$(touch {marker})"})
        self.assertEqual(0,result.returncode,result.stderr)
        self.assertFalse(Path(marker).exists())

    def test_unknown_current_plan_values_are_refused(self):
        for data in ({"version":1,"preset":"other","session":"classic","engine":"classic"},
                     {"version":1,"preset":"recommended","session":"strange","engine":"classic"}):
            with self.subTest(data=data):
                self.assertNotEqual(0,self.run_plan(data).returncode)

    def test_removed_menu_prompts_keys_and_packages_are_absent_from_installer(self):
        for text in ("Gaming packages", "Printer support", "Audio/video players",
                     "Optional Packages Installation", "Which browser would you like to install",
                     "EasyEffects", "Dolby Atmos", "video-downloader", "obs-studio-stable"):
            self.assertNotIn(text,TEXT)

    def test_deprecated_flags_are_accepted_ignored_by_the_single_entrypoint(self):
        for spelling in ("--browser", "--gaming", "--printer", "--audio", "--players", "--dolby"):
            self.assertIn(spelling,TEXT)
        self.assertIn("deprecated and ignored",TEXT)

if __name__=="__main__": unittest.main()
