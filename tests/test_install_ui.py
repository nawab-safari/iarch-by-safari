# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Plan and text-output contracts for the iArch-only installer wizard."""
from __future__ import annotations
import importlib.util
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("install_ui",ROOT/"install_ui.py")
ui=importlib.util.module_from_spec(spec); spec.loader.exec_module(ui)

class AnswerPlans(unittest.TestCase):
    def test_defaults_install_only_iarch_session_and_themes(self):
        plan=ui.default_plan()
        self.assertEqual(["classic"],plan["sessions"])
        self.assertEqual(set(ui.THEME_IDS),set(plan["themes"]))
        self.assertFalse(plan["bluetooth"])
        self.assertFalse(ui.DEPRECATED_PLAN_KEYS.intersection(plan))

    def test_aur_greeter_consent_answer_is_written_to_plan(self):
        plan = ui.plan_from_answers({"allow_aur_greeter": True})
        self.assertTrue(plan["allow_aur_greeter"])
        denied = ui.plan_from_answers({"allow_aur_greeter": False})
        self.assertFalse(denied["allow_aur_greeter"])
        self.assertTrue(ui.plan_from_answers({"allow_aur_greeter": "yes"})["allow_aur_greeter"])
        self.assertFalse(ui.plan_from_answers({"allow_aur_greeter": "no"})["allow_aur_greeter"])

    def test_sessions_and_themes_validate_as_lists(self):
        plan=ui.plan_from_answers({"preset":"custom","sessions":["classic","dynamic"],
                                  "themes":["ember","mono-ice"]})
        self.assertEqual("all",plan["session"])
        self.assertEqual(["classic","dynamic"],plan["sessions"])
        self.assertEqual(["ember","mono-ice"],plan["themes"])

    def test_invalid_session_or_theme_names_are_refused(self):
        for answers, key in (({"session":"games"},"session"),
                             ({"themes":["../unsafe"]},"themes"),
                             ({"sessions":[]},"sessions")):
            with self.subTest(answers=answers), self.assertRaisesRegex(ui.PlanError,key):
                ui.plan_from_answers(answers)

    def test_old_answers_are_accepted_and_ignored_with_one_note(self):
        old={"browser":"brave","gaming":"steam","printer":"yes","audio":"dolby",
             "players":"mpv","optional_all":"yes"}
        notice=io.StringIO()
        with redirect_stderr(notice): parsed=ui.parse_answers("\n".join(f"{k}={v}" for k,v in old.items()))
        self.assertFalse(ui.DEPRECATED_PLAN_KEYS.intersection(parsed))
        self.assertEqual(1,notice.getvalue().count("ignored"))
        plan=ui.plan_from_answers(old)
        self.assertFalse(ui.DEPRECATED_PLAN_KEYS.intersection(plan))

    def test_json_old_keys_are_ignored_and_current_keys_survive(self):
        parsed=ui.parse_answers(json.dumps({"gaming":["steam"],"sessions":["dynamic"],"themes":["ember"]}))
        self.assertEqual({"sessions":["dynamic"],"themes":["ember"]},parsed)

    def test_answers_syntax_errors_name_the_line(self):
        with self.assertRaisesRegex(ui.PlanError,"line 2"):
            ui.parse_answers("preset=custom\nbad line")

    def test_plans_write_atomically_and_read_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=ui.write_plan(Path(tmp)/"plan.json",ui.default_plan())
            self.assertEqual(ui.default_plan(),ui.read_plan(path))
            self.assertFalse(Path(str(path)+".tmp").exists())

class Presentation(unittest.TestCase):
    def test_all_health_statuses_are_plain_text_with_aligned_columns(self):
        rows=[("System","OK","Arch"),("Packages","WARNING","pending"),("Graphics","PROBLEM","missing")]
        lines=ui.status_lines(rows)
        self.assertEqual(3,len(lines))
        self.assertTrue(all("\\x1b" not in line and "^[" not in line for line in lines))
        starts=[line.index(state.lower()) for line,state in zip(lines,("OK","WARNING","PROBLEM"))]
        self.assertEqual(1,len(set(starts)))

    def test_summary_mentions_scope_backups_and_non_changes_not_removed_apps(self):
        lines=ui.summary_lines(ui.default_plan(),{"root_free_bytes":79_191_654_400})
        text="\n".join(lines).lower()
        self.assertIn("session",text); self.assertIn("themes",text); self.assertIn("backups",text)
        for retired in ("browser", "gaming", "printer support", "easyeffects", "dolby atmos", "obs-studio"):
            self.assertNotIn(retired,text)

    def test_done_screen_explains_login_switching_theme_and_undo(self):
        text="\n".join(ui.done_lines("manifest path","state path",ui.default_plan()))
        for item in ("login screen","iarch-theme apply","uninstall.sh","manifest"):
            self.assertIn(item,text.lower())

    def test_glyph_fallback_is_ascii(self):
        self.assertTrue(all(ord(ch)<128 for value in ui.glyphs(False).values() for ch in value))

class ScopeSafety(unittest.TestCase):
    def test_frontend_has_no_package_manager_or_install_side_effect(self):
        source=(ROOT/"install_ui.py").read_text()
        for token in ("subprocess.run", "pacman -S", "dnf install", "systemctl enable"):
            self.assertNotIn(token,source)

    def test_removed_application_groups_are_absent_from_current_plan_surface(self):
        source=(ROOT/"install_ui.py").read_text()
        start=source.index("def default_plan():")
        end=source.index("def plan_warnings(",start)
        plan_code=source[start:end].lower()
        for token in ("browser", "gaming", "printer", "easyeffects", "dolby", "vlc_plugins", "optional_all"):
            self.assertNotIn(token,plan_code)

if __name__=="__main__": unittest.main()
