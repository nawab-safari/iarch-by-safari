# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Contrast correction and stable palette-export goldens."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "iarch/settings-app"))
sys.path.insert(0, str(ROOT))
from iarch_settings.look import palette, record


class Palette(unittest.TestCase):
    def test_guard_is_deterministic_and_reports_each_adjustment(self):
        source = {"background": "#FFFFFF", "surface": "#FDFDFD",
                  "text": "#DDDDDD", "text-muted": "#CCCCCC"}
        fixed, audit = palette.guarded(source)
        self.assertEqual(source["text"], "#DDDDDD")
        self.assertEqual(fixed, palette.guarded(source)[0])
        for fg, bg in palette.TEXT_PAIRS:
            self.assertGreaterEqual(palette.contrast(fixed[fg], fixed[bg]), 4.5)
        self.assertTrue(audit["text_on_background"]["adjusted"])

    def test_all_exporters_are_stable_and_contain_shared_roles(self):
        colors = record.effective(Path("/tmp/no-such-look-home"))["palette"]
        expected = {"kitty": "background #10131a\nforeground #f4f6fb\ncursor #f4f6fb\nselection_background #5545a8\ncolor0 #151821\ncolor1 #ff6b7a\ncolor2 #58d68d\ncolor3 #f4c56a\ncolor4 #70b7ff\ncolor5 #c39bff\ncolor6 #42d6c4\ncolor7 #e5e9f0\ncolor8 #70798a\ncolor9 #ff8792\ncolor10 #75e6a3\ncolor11 #f9d78e\ncolor12 #8cc6ff\ncolor13 #d0b1ff\ncolor14 #70e4d5\ncolor15 #ffffff\n",
                    "fish": "set -g fish_color_normal #f4f6fb\nset -g fish_color_command #8b7cff\nset -g fish_color_quote #58d68d\nset -g fish_color_error #ff6b7a\nset -g fish_color_param #b7c0d0\nset -g fish_color_comment #596477\n",
                    "starship": "[palettes.iarch]\nbackground = \"#10131a\"\nsurface = \"#202633\"\ntext = \"#f4f6fb\"\ntext-muted = \"#b7c0d0\"\naccent = \"#8b7cff\"\naccent-2 = \"#42d6c4\"\nsuccess = \"#58d68d\"\nwarning = \"#f4c56a\"\ndanger = \"#ff6b7a\"\ninfo = \"#70b7ff\"\n"}
        expected.update({
            "gtk": "@define-color iarch_background #10131a;\n@define-color iarch_surface #202633;\n@define-color iarch_surface_high #2b3342;\n@define-color iarch_outline #596477;\n@define-color iarch_text #f4f6fb;\n@define-color iarch_text_muted #b7c0d0;\n@define-color iarch_accent #8b7cff;\n@define-color iarch_accent_2 #42d6c4;\n@define-color iarch_success #58d68d;\n@define-color iarch_warning #f4c56a;\n@define-color iarch_danger #ff6b7a;\n@define-color iarch_info #70b7ff;\n@define-color iarch_selection #5545a8;\n@define-color iarch_link #83bdff;\n",
            "thunar-css": ":root {\n  --iarch-background: #10131a;\n  --iarch-surface: #202633;\n  --iarch-text: #f4f6fb;\n  --iarch-text-muted: #b7c0d0;\n  --iarch-accent: #8b7cff;\n  --iarch-outline: #596477;\n}\n",
            "bar": "[palette]\nbackground = \"#10131a\"\nsurface = \"#202633\"\ntext = \"#f4f6fb\"\naccent = \"#8b7cff\"\naccent_2 = \"#42d6c4\"\nsuccess = \"#58d68d\"\nwarning = \"#f4c56a\"\ndanger = \"#ff6b7a\"\n",
            "wallpaper": "{\n  \"accent\": \"#8b7cff\",\n  \"accent_2\": \"#42d6c4\",\n  \"background\": \"#10131a\",\n  \"text\": \"#f4f6fb\"\n}\n"})
        for name, golden in expected.items():
            actual = palette.EXPORTERS[name](colors)
            self.assertEqual(golden, actual, name)

    def test_exporter_names_are_closed(self):
        self.assertEqual({"kitty", "fish", "starship", "gtk", "thunar-css", "bar", "wallpaper"},
                         set(palette.EXPORTERS))


if __name__ == "__main__":
    unittest.main()
