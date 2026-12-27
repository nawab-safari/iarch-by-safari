# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""One-door CLI, compatibility shims and generated single-installer smoke tests."""
from __future__ import annotations
import hashlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class InstallerModes(unittest.TestCase):
    def run_cmd(self, *args, env=None):
        return subprocess.run([str(ROOT/"install.sh"), *args], cwd=ROOT, text=True,
                              capture_output=True, env=env, timeout=30)

    def test_help_lists_the_supported_single_door_modes_and_flags(self):
        result=self.run_cmd("--help")
        self.assertEqual(0,result.returncode,result.stderr)
        for name in ("--session", "--themes", "--engine", "--preset", "--dry-run",
                     "--resume", "--repair", "--update", "--uninstall", "--doctor",
                     "--yes", "--plain", "--answers", "--allow-derivative",
                     "--preflight-only"):
            self.assertIn(name,result.stdout)

    def test_bad_mode_values_are_refused_before_any_change(self):
        for args in (("--session", "gnome"), ("--engine", "bogus"),
                     ("--preset", "huge"), ("--themes", "../bad")):
            result=self.run_cmd(*args)
            self.assertEqual(2,result.returncode,(args,result.stdout,result.stderr))
            self.assertIn("ERROR:",result.stderr)

    def test_doctor_is_read_only_json_and_dry_run_has_no_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            env=dict(os.environ, HOME=tmp, NO_COLOR="1")
            doctor=self.run_cmd("--doctor",env=env)
            self.assertEqual(0,doctor.returncode,doctor.stderr)
            self.assertTrue(doctor.stdout.startswith("{\n"))
            dry=self.run_cmd("--dry-run", "--session", "dynamic", "--themes", "none",env=env)
            self.assertEqual(30,dry.returncode)
            self.assertIn("No package, config, service",dry.stdout)
            self.assertEqual([],list(Path(tmp).iterdir()))

    def test_fedora_preflight_is_read_only_before_root_and_unknown_flags_refuse(self):
        preflight = self.run_cmd("--distro", "fedora", "--preflight-only")
        self.assertEqual(0, preflight.returncode, preflight.stderr)
        self.assertIn("Hardware & compatibility (read-only)", preflight.stdout)
        self.assertNotIn("dnf install", preflight.stdout)

        adapter = subprocess.run(["bash", str(ROOT / "lib/installer-modes/fedora.sh"), "--bogus"],
                                 cwd=ROOT, text=True, capture_output=True, timeout=15)
        self.assertEqual(2, adapter.returncode)
        self.assertIn("unknown argument", adapter.stderr)

    def test_retired_software_flags_are_accepted_and_ignored(self):
        for args in (("--browser", "firefox"), ("--gaming=steam",), ("--printer", "yes"),
                     ("--audio", "dolby"), ("--yay",)):
            result = self.run_cmd(*args, "--help")
            self.assertEqual(0, result.returncode, (args, result.stderr))
            self.assertIn("deprecated and ignored", result.stderr)

    def test_retired_flags_are_one_line_notices_in_plain_yes_legacy_and_all_modes(self):
        for mode in (("--plain",), ("--yes",), ("--session", "legacy"),
                     ("--session", "all")):
            result = self.run_cmd(*mode, "--browser", "firefox", "--help")
            self.assertEqual(0, result.returncode, (mode, result.stderr))
            notices = [line for line in result.stderr.splitlines()
                       if "deprecated and ignored" in line]
            self.assertEqual(1, len(notices), (mode, result.stderr))

    def test_old_entrypoints_are_two_line_migration_shims(self):
        for relative in ("fedora_install.sh","legacy/legacy-install.sh",
                         "legacy/install-v4-session.sh","uninstall.sh"):
            path=ROOT/relative
            lines=path.read_text().splitlines()
            self.assertEqual(2,len(lines),relative)
            self.assertIn("moved to ./install.sh",lines[1])
            self.assertIn("install.sh",lines[1])
            result=subprocess.run([str(path),"--help"],cwd=ROOT,text=True,
                                  capture_output=True,timeout=20)
            self.assertEqual(0,result.returncode,(relative,result.stderr))
            self.assertIn("Usage: ./install.sh",result.stdout)

    def test_single_file_builder_embeds_repo_and_matches_help_and_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/"dist/install.sh"
            built=subprocess.run([str(ROOT/"tools/build_single_installer.sh"),str(target)],
                                 cwd=ROOT,text=True,capture_output=True,timeout=120)
            self.assertEqual(0,built.returncode,built.stderr)
            self.assertTrue(target.is_file())
            checksum=Path(str(target)+".sha256").read_text().split()[0]
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(),checksum)
            generated=subprocess.run([str(target),"--help"],text=True,capture_output=True,timeout=60)
            repository=subprocess.run([str(ROOT/"install.sh"),"--help"],cwd=ROOT,
                                      text=True,capture_output=True,timeout=20)
            self.assertEqual(0,generated.returncode,generated.stderr)
            self.assertEqual(repository.stdout,generated.stdout)
            legacy_option=subprocess.run([str(target),"--browser","firefox","--help"],
                                          text=True,capture_output=True,timeout=60)
            self.assertEqual(0,legacy_option.returncode,legacy_option.stderr)
            self.assertIn("deprecated and ignored",legacy_option.stderr)
            self.assertEqual(1,len([line for line in legacy_option.stderr.splitlines()
                                    if "deprecated and ignored" in line]))

if __name__=="__main__": unittest.main()
