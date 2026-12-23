# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Safety and record tests for the static wallpaper library."""
import sys
import tempfile
import unittest
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from iarch.cli import wallpaper_library as wl

class WallpaperLibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir()
        self.source = Path(self.temp.name) / "source.png"
        Image.new("RGB", (32, 24), "#345678").save(self.source)

    def tearDown(self): self.temp.cleanup()

    def test_import_verifies_image_and_creates_bounded_preview(self):
        item = wl.import_image(self.source, self.home)
        self.assertEqual((32, 24), (item["width"], item["height"]))
        self.assertTrue(Path(item["path"]).is_file())
        self.assertTrue(Path(item["thumbnail"]).is_file())
        self.assertEqual(item["id"], wl.list_images(self.home)[0]["id"])

    def test_import_rejects_symlink_nonimage_and_oversize(self):
        link = self.home / "link.png"; link.symlink_to(self.source)
        with self.assertRaisesRegex(wl.WallpaperError, "non-symlink"):
            wl.import_image(link, self.home)
        bad = self.home / "bad.png"; bad.write_bytes(b"not an image")
        with self.assertRaises(wl.WallpaperError): wl.import_image(bad, self.home)
        huge = self.home / "huge.png"
        with huge.open("wb") as stream: stream.truncate(wl.MAX_IMPORT + 1)
        with self.assertRaisesRegex(wl.WallpaperError, "between"):
            wl.import_image(huge, self.home)

    def test_optimizer_creates_bounded_webp_derivative_without_touching_original(self):
        item = wl.import_image(self.source, self.home)
        original = Path(item["path"]).read_bytes()
        derived = wl.optimize_image(item["id"], "low-resource", self.home)
        self.assertTrue(derived["path"].endswith(".webp"))
        self.assertLessEqual(derived["width"], 1920)
        self.assertEqual(original, Path(item["path"]).read_bytes())
        with self.assertRaisesRegex(wl.WallpaperError, "unknown optimization"):
            wl.optimize_image(item["id"], "unsafe", self.home)

    def test_time_schedule_validation_and_local_clock_resolution(self):
        from datetime import datetime
        item = wl.import_image(self.source, self.home)
        path = wl.save_time_schedule("day-night", {"07:00": item["id"], "19:00": item["id"]}, self.home)
        self.assertEqual(item["id"], wl.scheduled_image(path, now=datetime(2026, 1, 1, 6, 30), home=self.home))
        self.assertEqual(item["id"], wl.scheduled_image(path, now=datetime(2026, 1, 1, 12, 0), home=self.home))
        with self.assertRaisesRegex(wl.WallpaperError, "local time"):
            wl.save_time_schedule("bad", {"24:00": item["id"]}, self.home)
        with self.assertRaisesRegex(wl.WallpaperError, "outside the library"):
            wl.save_time_schedule("bad-id", {"12:00": "unknown"}, self.home)

    def test_assignments_and_slideshow_reject_unknown_ids_and_bad_interval(self):
        item = wl.import_image(self.source, self.home)
        output = wl.assign("DP-1", item["id"], self.home)
        self.assertIn(item["id"], output.read_text())
        with self.assertRaisesRegex(wl.WallpaperError, "verified library"):
            wl.assign("DP-2", "../escape", self.home)
        path = wl.save_slideshow("daily", [item["id"]], 3600, self.home)
        self.assertTrue(path.is_file())
        with self.assertRaisesRegex(wl.WallpaperError, "interval"):
            wl.save_slideshow("bad", [item["id"]], 1, self.home)
        with self.assertRaisesRegex(wl.WallpaperError, "already exists"):
            wl.save_slideshow("daily", [item["id"]], 3600, self.home)

if __name__ == "__main__": unittest.main()
