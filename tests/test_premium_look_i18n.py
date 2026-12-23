# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The new Apps page's Urdu strings compile into the package catalog."""
import gettext
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LookUrduCatalog(unittest.TestCase):
    def test_compiler_is_reproducible_and_labels_translate(self):
        result = subprocess.run([sys.executable, str(ROOT / "tools/compile_po.py"), "--check"],
                                cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        catalog = gettext.translation("iarch-settings",
            localedir=str(ROOT / "iarch/settings-app/po"), languages=["ur"], fallback=False)
        self.assertEqual("ایپس اور ٹرمینلز", catalog.gettext("Apps and Terminals"))
        self.assertEqual("پیش منظر", catalog.gettext("Preview"))
        self.assertEqual("واپس پلٹائیں", catalog.gettext("Revert"))


if __name__ == "__main__":
    unittest.main()
