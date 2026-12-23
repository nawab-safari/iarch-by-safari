# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Safety properties of the shared look record and managed file engine."""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "iarch/settings-app"))
sys.path.insert(0, str(ROOT))
from iarch_settings.look import core


class LookCore(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT / "data/look/default.json").read_text())

    @unittest.skipUnless(importlib.util.find_spec("jsonschema"),
                         "jsonschema is an optional CI validation dependency")
    def test_default_record_validates_against_schema_and_core(self):
        import jsonschema
        schema = json.loads((ROOT / "data/schemas/look.schema.json").read_text())
        jsonschema.validate(self.record, schema)
        core.validate_look(self.record)

    def test_app_switch_records_reject_unknown_ids_and_non_boolean_values(self):
        from iarch_settings.look import app_settings
        with tempfile.TemporaryDirectory() as td:
            home=Path(td); target=app_settings.path(home); target.parent.mkdir(parents=True)
            target.write_text(json.dumps({"_copyright":"Copyright (C) 2026 Safari — GPL-3.0-or-later","version":1,"apps":{"fish":True,"not-an-app":True}}))
            with self.assertRaisesRegex(core.LookError,"unknown app ids"):
                app_settings.load(home)
            target.write_text(json.dumps({"_copyright":"Copyright (C) 2026 Safari — GPL-3.0-or-later","version":1,"apps":{"fish":"yes"}}))
            with self.assertRaisesRegex(core.LookError,"booleans"):
                app_settings.load(home)

    def test_app_switch_write_rejects_truthy_non_boolean_values(self):
        from iarch_settings.look import app_settings
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(core.LookError,"must be a boolean"):
                app_settings.set_enabled("fish","false",Path(td))

    def test_settings_app_switches_reject_unknown_ids(self):
        from iarch_settings.look import app_settings
        with tempfile.TemporaryDirectory() as td:
            home=Path(td); target=home/'.config/iarch/settings.json'; target.parent.mkdir(parents=True)
            target.write_text(json.dumps({"look_apps":{"fish":True,"unknown":False}}))
            with self.assertRaisesRegex(core.LookError,"unknown look_apps ids"):
                app_settings.load(home)

    def test_thunar_preset_apply_and_undo_preserve_user_stylesheet(self):
        from iarch_settings.services import thunar
        with tempfile.TemporaryDirectory() as td:
            home=Path(td); target=home/'.config/gtk-3.0/gtk.css'; target.parent.mkdir(parents=True)
            original='window { padding: 2px; }\n'
            target.write_text(original)
            thunar.apply_preset('compact',home,self.record['palette'],root=ROOT)
            applied=target.read_text()
            self.assertTrue(applied.startswith(original))
            self.assertIn('ThunarWindow treeview.view',applied)
            self.assertIn('4.32px',applied)
            self.assertTrue(thunar.undo(home))
            self.assertEqual(original,target.read_text())

    def test_thunar_managed_accelerator_preserves_and_checks_existing_keys(self):
        from iarch_settings.services import thunar
        with tempfile.TemporaryDirectory() as td:
            home=Path(td); target=home/'.config/Thunar/accels.scm'; target.parent.mkdir(parents=True)
            target.write_text('(gtk_accel_path "<Actions>/ThunarActions/open-home" "<Primary><Alt>x")\\n')
            thunar.add_managed_accelerator(home)
            self.assertIn('<Actions>/ThunarActions/open-home',target.read_text())
            self.assertIn(thunar.MANAGED_ACTION_ID,target.read_text())
            with self.assertRaisesRegex(thunar.ThunarError,'already assigned'):
                thunar.add_managed_accelerator(home,'<Primary><Alt>x')
            self.assertTrue(thunar.remove_managed_accelerator(home))
            self.assertIn('open-home',target.read_text())
            self.assertNotIn(thunar.MANAGED_ACTION_ID,target.read_text())

    def test_thunar_managed_action_merge_preserves_unrelated_action_xml(self):
        import xml.etree.ElementTree as ET
        from iarch_settings.services import thunar
        with tempfile.TemporaryDirectory() as td:
            home=Path(td); target=home/'.config/Thunar/uca.xml'; target.parent.mkdir(parents=True)
            target.write_text('<?xml version="1.0"?><actions><action><name>Mine</name><unique-id>user-action</unique-id></action></actions>')
            thunar.merge_managed_action(home)
            tree=ET.parse(target); ids=[x.findtext('unique-id') for x in tree.getroot().findall('action')]
            self.assertIn('user-action',ids); self.assertEqual(1,ids.count(thunar.MANAGED_ACTION_ID))
            thunar.merge_managed_action(home)
            tree=ET.parse(target); ids=[x.findtext('unique-id') for x in tree.getroot().findall('action')]
            self.assertEqual(1,ids.count(thunar.MANAGED_ACTION_ID))
            self.assertTrue(thunar.remove_managed_action(home))
            self.assertEqual(['user-action'],[x.findtext('unique-id') for x in ET.parse(target).getroot().findall('action')])

    def test_thunar_malformed_action_xml_is_left_untouched(self):
        from iarch_settings.services import thunar
        with tempfile.TemporaryDirectory() as td:
            home=Path(td); target=home/'.config/Thunar/uca.xml'; target.parent.mkdir(parents=True); target.write_text('<actions')
            with self.assertRaisesRegex(thunar.ThunarError,'malformed'):
                thunar.merge_managed_action(home)
            self.assertEqual('<actions',target.read_text())

    def test_thunar_hidden_file_preference_uses_fixed_xfconf_argv_and_undo(self):
        from unittest.mock import patch
        from iarch_settings.services import thunar, runner
        replies=[runner.Outcome(['xfconf-query'],runner.OK,0,'false'),
                 runner.Outcome(['xfconf-query'],runner.OK,0,'')]
        with patch('iarch_settings.services.runner.run',side_effect=replies) as call:
            self.assertEqual('Hidden files shown.',thunar.set_hidden_files(True))
            self.assertEqual(('-c','thunar','-p','/last-show-hidden','--create','-t','bool','-s','true'),call.call_args_list[1].args[1])
        with patch('iarch_settings.services.runner.run',return_value=runner.Outcome(['xfconf-query'],runner.OK,0,'true')):
            self.assertEqual('Hidden files are shown.',thunar.hidden_files_status())

    def test_thunar_bookmarks_merge_and_remove_only_managed_entries(self):
        from iarch_settings.services import thunar
        with tempfile.TemporaryDirectory() as td:
            home=Path(td); (home/'Downloads').mkdir()
            target=home/'.config/gtk-3.0/bookmarks'; target.parent.mkdir(parents=True)
            target.write_text('file:///mnt/archive Archive\n')
            thunar.add_standard_bookmarks(home)
            first=target.read_text()
            self.assertIn('file:///mnt/archive Archive',first)
            self.assertIn((home/'Downloads').as_uri()+' Downloads',first)
            thunar.add_standard_bookmarks(home)
            self.assertEqual(first,target.read_text())
            self.assertTrue(thunar.remove_standard_bookmarks(home))
            self.assertEqual('file:///mnt/archive Archive\n',target.read_text())

    def test_thunar_undo_refuses_stale_changes(self):
        from iarch_settings.services import thunar
        with tempfile.TemporaryDirectory() as td:
            home=Path(td); thunar.apply_preset('balanced',home,self.record['palette'],root=ROOT)
            target=home/'.config/gtk-3.0/gtk.css'; target.write_text(target.read_text()+'/* user edit */\n')
            with self.assertRaisesRegex(thunar.ThunarError,'changed'):
                thunar.undo(home)

    def test_thunar_stylesheet_template_is_scoped_and_merges_user_gtk_css(self):
        from iarch_settings.look.engine import Engine
        with tempfile.TemporaryDirectory() as td:
            home=Path(td); target=home/'.config/gtk-3.0/gtk.css'; target.parent.mkdir(parents=True)
            target.write_text('window { padding: 2px; }\n')
            engine=Engine(ROOT,home,home/'.local/state/iarch')
            rendered=engine.render_outputs('thunar',self.record)
            self.assertEqual(1,len(rendered))
            self.assertEqual(target,rendered[0][0])
            css=rendered[0][1].decode()
            self.assertTrue(css.startswith('window { padding: 2px; }'))
            self.assertIn('ThunarWindow treeview.view',css)
            self.assertIn('/* >>> iArch managed >>> */',css)
            self.assertIn(self.record['palette']['accent'],css)

    def test_effective_record_reads_existing_theme_palette_and_font_settings(self):
        from iarch_settings.look.record import effective
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            config = home / ".config/iarch"
            config.mkdir(parents=True)
            (config / "settings.json").write_text(json.dumps({
                "theme": {"colour_preset": "violet-dusk"},
                "fonts": {"ui_family": "Chosen UI", "mono_family": "Chosen Mono"},
                "animation": {"preset": "snappy", "speed": 1.2, "reduce_motion": True},
                "effects": {"blur": False, "shadows": False}
            }))
            found = effective(home)
        self.assertEqual("#1A151C", found["palette"]["background"])
        self.assertEqual("Chosen UI", found["fonts"]["ui"])
        self.assertEqual("Chosen Mono", found["fonts"]["mono"])
        self.assertEqual("snappy", found["motion"]["personality"])
        self.assertTrue(found["motion"]["reduce"])
        self.assertFalse(found["effects"]["blur"])
        self.assertEqual("violet-dusk", found["apps"]["kitty"])

    def test_active_user_look_overrides_the_derived_default(self):
        from iarch_settings.look.record import effective
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            destination = home / ".config/iarch/look.json"
            destination.parent.mkdir(parents=True)
            custom = json.loads(json.dumps(self.record))
            custom["palette"]["accent"] = "#123456"
            destination.write_text(json.dumps(custom))
            found = effective(home)
        self.assertEqual("#123456", found["palette"]["accent"])
        self.assertIn("text_on_background", found["contrast_adjustments"])

    def test_unknown_keys_and_non_hex_colors_are_rejected(self):
        bad = dict(self.record, shell_command="echo unsafe")
        with self.assertRaisesRegex(core.LookError, "unknown look keys"):
            core.validate_look(bad)
        bad = json.loads(json.dumps(self.record))
        bad["palette"]["accent"] = "red; {{ injection }}"
        with self.assertRaisesRegex(core.LookError, "hexadecimal"):
            core.validate_look(bad)

    def test_template_is_literal_substitution_and_supports_rgb(self):
        self.assertEqual("#8b7cff / 139, 124, 255", core.render(
            "{{ palette.accent }} / {{ palette.accent.rgb }}", self.record))
        with self.assertRaisesRegex(core.LookError, "missing look value"):
            core.render("{{ palette.not_a_role }}", self.record)
        with self.assertRaisesRegex(core.LookError, "unsupported or malformed"):
            core.render("{{ __import__('os') }}", self.record)

    def test_marker_merge_preserves_user_bytes_and_is_idempotent(self):
        existing = "user header\n\n# >>> iArch >>>\nold\n# <<< iArch <<<\nuser footer\n"
        merged, changed = core.merge_managed(existing, "new line")
        self.assertTrue(changed)
        self.assertTrue(merged.startswith("user header\n"))
        self.assertTrue(merged.endswith("user footer\n"))
        same, changed = core.merge_managed(merged, "new line")
        self.assertFalse(changed)
        self.assertEqual(merged, same)

    def test_stylesheet_merge_uses_css_comments_and_preserves_user_rules(self):
        opening, closing = "/* >>> iArch managed >>> */", "/* <<< iArch managed <<< */"
        before = "/* user-owned */\nwindow { padding: 2px; }\n"
        merged, changed = core.merge_managed(before, "ThunarWindow { color: #123456; }", opening, closing)
        self.assertTrue(changed is False)
        self.assertTrue(merged.startswith(before))
        self.assertIn(opening, merged)
        updated, changed = core.merge_managed(merged, "ThunarWindow { color: #abcdef; }", opening, closing)
        self.assertTrue(changed)
        self.assertEqual(1, updated.count(opening))
        self.assertIn("window { padding: 2px; }", updated)

    def test_ambiguous_or_unclosed_markers_refuse(self):
        with self.assertRaisesRegex(core.LookError, "incomplete"):
            core.merge_managed("# >>> iArch >>>\nno close", "x")
        with self.assertRaisesRegex(core.LookError, "multiple"):
            core.merge_managed("# >>> iArch >>>\na\n# <<< iArch <<<\n# >>> iArch >>>\nb\n# <<< iArch <<<", "x")

    def test_manifest_target_cannot_escape_home(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            self.assertEqual(home / ".config/app.conf", core.target_path(home, ".config/app.conf"))
            for bad in ("../outside", "/etc/passwd"):
                with self.assertRaises(core.LookError):
                    core.target_path(home, bad)

    def test_atomic_write_backs_up_old_bytes_and_rotates(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            target, backups = root / "home/app.conf", root / "backups"
            target.parent.mkdir()
            target.write_bytes(b"original")
            backup = core.atomic_write(target, b"managed", backups)
            self.assertEqual(b"managed", target.read_bytes())
            self.assertIsNotNone(backup)
            self.assertEqual(b"original", backup.read_bytes())


if __name__ == "__main__":
    unittest.main()
