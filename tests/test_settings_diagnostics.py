# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Settings crash logging, self-check, and read-only doctor diagnostics."""
from __future__ import annotations
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "iarch" / "settings-app"))
sys.path.insert(0, str(ROOT))
from iarch_settings import diagnostics, gtkenv
from iarch_settings.widgets import app
from iarch.cli import iarch_doctor

class DiagnosticsTests(unittest.TestCase):
    def test_error_log_includes_timestamp_versions_and_traceback_with_private_mode(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "state/iarch/settings-error.log"
            with mock.patch.object(diagnostics, "LOG_PATH", target), \
                 mock.patch.object(diagnostics.version, "read_version", return_value="9.8.7"), \
                 mock.patch.object(gtkenv, "describe", return_value="GTK 4.12, libadwaita 1.6"):
                d = diagnostics.Diagnostics()
                try: raise RuntimeError("diagnostic regression")
                except RuntimeError as exc:
                    detail = d.record("Uncaught Python exception", "Traceback: diagnostic regression")
            text = target.read_text()
            self.assertIn("Timestamp:", text)
            self.assertIn("Application: 9.8.7", text)
            self.assertIn("GTK 4.12, libadwaita 1.6", text)
            self.assertIn("Traceback: diagnostic regression", detail)
            self.assertEqual(0o600, target.stat().st_mode & 0o777)
            self.assertEqual(0o700, target.parent.stat().st_mode & 0o777)

    def test_uncaught_exception_records_and_presents_without_exiting(self):
        d = diagnostics.Diagnostics()
        with mock.patch.object(d, "record", return_value="details") as record, \
             mock.patch.object(d, "_present") as present:
            try: raise ValueError("failure cause")
            except ValueError as exc:
                d.exception_hook(type(exc), exc, exc.__traceback__)
        record.assert_called_once()
        self.assertIn("failure cause", record.call_args.args[1])
        present.assert_called_once()
        self.assertIn("Copy", present.call_args.args[2])

    def test_glib_critical_is_recorded_and_presented(self):
        d = diagnostics.Diagnostics()
        with mock.patch.object(d, "record", return_value="critical details") as record, \
             mock.patch.object(d, "_present") as present:
            d.glib_critical("Gtk", None, "test critical")
        self.assertIn("test critical", record.call_args.args[1])
        present.assert_called_once()

    def test_missing_toolkit_self_check_is_one_plain_message(self):
        stderr = io.StringIO()
        with mock.patch.object(gtkenv, "available", return_value=False), \
             mock.patch.object(gtkenv, "describe", return_value="GTK unavailable; install python-gobject"), \
             contextlib.redirect_stderr(stderr):
            code = app.main(["--debug"])
        self.assertEqual(1, code)
        self.assertEqual("GTK unavailable; install python-gobject\n", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_settings_doctor_is_read_only_and_names_supported_package_sets(self):
        parser = iarch_doctor.build_parser()
        args = parser.parse_args(["settings", "--json"])
        with mock.patch.object(iarch_doctor, "settings_report", return_value={
                "distribution": "unknown", "python": "3", "application_version": "1",
                "pygobject": False, "gtk4_libadwaita_typelibs": False,
                "missing": ["PyGObject missing"], "icon_theme": "unknown",
                "noto_sans_font_match": "unknown", "install_packages": [],
                "verified_package_sets": {"arch": ["python-gobject"],
                                           "fedora": ["python3-gobject"]}}), \
             contextlib.redirect_stdout(io.StringIO()) as stdout:
            result = iarch_doctor.cmd_settings(args)
        self.assertEqual(iarch_doctor.EXIT_FAILED, result)
        self.assertIn('"check": "settings"', stdout.getvalue())
        self.assertIn('"verdict": "error"', stdout.getvalue())
        self.assertIn('"python3-gobject"', stdout.getvalue())

if __name__ == "__main__": unittest.main()
