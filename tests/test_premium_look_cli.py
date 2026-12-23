# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The public iarch-look command with an isolated temporary HOME."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "iarch/cli/iarch_look.py"


class LookCLI(unittest.TestCase):
    def call_cli(self, home, *args):
        return subprocess.run([sys.executable, str(CLI), "--home", str(home), *args],
                              cwd=ROOT, capture_output=True, text=True, check=False,
                              env={**os.environ, "HOME": str(home)})

    def test_status_json_and_dry_run_never_write_target(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            result = self.call_cli(home, "status", "--json")
            self.assertEqual(0, result.returncode, result.stderr)
            rows = json.loads(result.stdout)
            self.assertEqual({"fish", "prompt", "kitty", "thunar", "bar", "dock", "wallpaper"},
                             {row["app"] for row in rows})
            dry = self.call_cli(home, "apply", "--dry-run")
            self.assertEqual(0, dry.returncode, dry.stderr)
            self.assertIn("fish:", dry.stdout)
            self.assertFalse((home / ".config/fish/conf.d/90-iarch-look.fish").exists())

    def test_enable_switch_is_schema_checked_and_user_scoped(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            result = self.call_cli(home, "enable", "kitty", "off")
            self.assertEqual(0, result.returncode, result.stderr)
            record = json.loads((home / ".config/iarch/apps.json").read_text())
            self.assertFalse(record["apps"]["kitty"])
            settings = json.loads((home / ".config/iarch/settings.json").read_text())
            self.assertFalse(settings["look_apps"]["kitty"])
            bad = self.call_cli(home, "enable", "unlisted", "on")
            self.assertNotEqual(0, bad.returncode)
            self.assertIn("unknown app", bad.stderr)

    def test_preview_is_text_and_contains_palette(self):
        with tempfile.TemporaryDirectory() as td:
            result = self.call_cli(Path(td), "preview", "fish")
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertIn("#", result.stdout)
            self.assertIn("fish:", result.stdout)


if __name__ == "__main__":
    unittest.main()
