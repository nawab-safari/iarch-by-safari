import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "LIVE-TEST-REPORT-2026-12-31.md"


class LiveDocumentationTests(unittest.TestCase):
    def test_no_absolute_assurance_phrases_in_readme_or_docs(self):
        forbidden = ("100% secure", "fully tested", "guaranteed safe", "no bugs")
        files = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
        found = []
        for path in files:
            text = path.read_text(encoding="utf-8").casefold()
            for phrase in forbidden:
                if phrase in text:
                    found.append(f"{path.relative_to(ROOT)} contains {phrase!r}")
        self.assertEqual(found, [])

    def test_readme_and_report_verification_dates_and_version_match(self):
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        report = REPORT.read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")

        self.assertIn(f"**Repository version:** `{version}`", report)
        self.assertIn(f"repository version {version}", readme)
        evidence_date = "2026-12-30"
        self.assertIn(f"evidence dated {evidence_date}", readme)
        self.assertIn(f"dated {evidence_date}", report)

        # Both files must expose the same three verification categories and rows.
        categories = (
            "Verified live",
            "Verified by automated tests only",
            "Not yet verified",
        )
        for category in categories:
            self.assertIn(category, readme)
            self.assertIn(category, report)
        for unverified in (
            "Hyprland session visuals", "every shortcut", "lock screen",
            "notifications", "bar", "dock", "live wallpapers", "Fedora",
            "fresh-VM install",
        ):
            self.assertIn(unverified, readme)
            self.assertIn(unverified, report)


if __name__ == "__main__":
    unittest.main()
