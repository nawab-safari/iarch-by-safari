#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The report's answer per distribution, against fixtures rather than the host.

The rule this file pins is the one the installer's friendliness rests on: a machine
that installs from Arch's repositories with pacman is not refused, it is warned about
and confirmed. `Arch-based` is a fact about the machine (pacman, /etc/pacman.conf and
one of os-release's ID/ID_LIKE, /etc/arch-release, or the core and extra repositories),
not a substring of a distribution's name, and a machine that merely says `ID_LIKE=arch`
while having no pacman is still a blocker.

Every fixture is a `--json` report captured from the shape `collect()` returns, with a
`_why` line saying which real machine it stands for. They are read, never generated, so
a probe changing its mind is a failure here and not a surprise on somebody's laptop.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests" / "fixtures" / "preflight"

spec = importlib.util.spec_from_file_location("preflight", REPO / "tools" / "preflight.py")
preflight = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preflight)


def fixture(name: str) -> dict:
    with (FIXTURES / f"{name}.json").open(encoding="utf-8") as handle:
        report = json.load(handle)
    report.pop("_why", None)
    # Everything collect() returns that these tests do not set: a report read from a
    # file written by an older build has no new keys, and that is itself a case below.
    report.setdefault("blackarch", False)
    report.setdefault("arch_based", False)
    report.setdefault("live_media", False)
    report.setdefault("live_reasons", [])
    report.setdefault("gpu_vendor", "unknown")
    report.setdefault("gpu_vendor_ambiguous", False)
    report.setdefault("pacman_repos", [])
    report.setdefault("distro_like", "")
    report.setdefault("official_fedora", False)
    report.setdefault("dnf", "Not found")
    report.setdefault("nvidia", False)
    report.setdefault("nvidia_module_loaded", False)
    report.setdefault("pacman_lock", False)
    report.setdefault("sudo", "Available")
    report.setdefault("hyprland_command", "Not found")
    report.setdefault("network", "GitHub reachable")
    return report


#: The Hyprland warning is about a package that is not installed yet, not about which
#: distribution this is, so it is filtered out of the assertions below. Leaving it in
#: would make every expectation here a list of two findings whose second element is
#: noise, and the subject of this file is the first one.
HYPRLAND = "Hyprland is not on PATH yet"


def findings_for(report, target="arch", allow_derivative=False):
    return [(kind, text) for kind, text in
            preflight.effective(preflight.findings(report, target), allow_derivative)
            if HYPRLAND not in text]


def kinds(report, target="arch", allow_derivative=False):
    return [kind for kind, _ in findings_for(report, target, allow_derivative)]


def raw_kinds(report, target="arch"):
    """The findings before the derivative decision is made: DERIVATIVE is its own kind."""
    return [kind for kind, text in preflight.findings(report, target) if HYPRLAND not in text]


def texts(report, target="arch", allow_derivative=False):
    return [text for _, text in findings_for(report, target, allow_derivative)]


class EveryFixtureIsAFixtureOfSomething(unittest.TestCase):
    """A fixture that lost its explanation is a file nobody can check."""

    def test_every_fixture_parses_and_says_which_machine_it_stands_for(self):
        names = sorted(path.stem for path in FIXTURES.glob("*.json"))
        self.assertGreaterEqual(len(names), 8, names)
        for name in names:
            with self.subTest(fixture=name):
                raw = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
                self.assertIn("_why", raw, f"{name}.json does not say what it stands for")
                self.assertIn("os_id", raw, f"{name}.json has no distribution to identify")
                self.assertIsInstance(raw["root_free_bytes"], int)


class VanillaArchIsTheOnlySilentMachine(unittest.TestCase):
    def test_vanilla_arch_has_nothing_to_report(self):
        self.assertEqual([], preflight.findings(fixture("arch-vanilla")))

    def test_blackarch_has_nothing_to_report_either(self):
        """BlackArch is the expected machine, not the tolerated one."""
        self.assertEqual([], preflight.findings(fixture("blackarch")))
        self.assertEqual("blackarch", preflight.derivative_name(fixture("blackarch")))


class ADerivativeIsAWarningAndNotARefusal(unittest.TestCase):
    """EndeavourOS, Manjaro and CachyOS all install from Arch's repositories."""

    def test_arch_based_derivatives_reach_the_derivative_answer(self):
        # `cachyos` ships a loaded NVIDIA module in its fixture, so its one extra finding
        # is the graphics warning: what this asserts is the derivative finding, present.
        for name in ("endeavouros", "manjaro", "cachyos"):
            with self.subTest(derivative=name):
                report = fixture(name)
                self.assertTrue(report["arch_based"], f"{name} fixture is not Arch-based")
                self.assertEqual("arch", preflight.family(report))
                self.assertIn("DERIVATIVE", raw_kinds(report),
                              f"{name} should reach the derivative answer")

    def test_the_derivative_warning_says_packages_come_from_arch_repositories(self):
        for name in ("endeavouros", "manjaro", "cachyos"):
            with self.subTest(derivative=name):
                text = texts(fixture(name))[0]
                self.assertIn("Arch-based derivative", text)
                self.assertIn("Arch repositories", text)
                self.assertIn("unverified", text,
                              "a warning that does not say what is unverified is a shrug")

    def test_an_allowed_derivative_is_a_warning_and_a_refused_one_is_a_blocker(self):
        report = fixture("endeavouros")
        self.assertEqual(["BLOCKER"], kinds(report))
        self.assertEqual(["WARN"], kinds(report, allow_derivative=True))

    def test_allowing_the_derivative_does_not_excuse_a_real_blocker(self):
        report = fixture("blocked-pacman-lock")
        report.update(arch_based=True, official_arch=False, os="EndeavourOS",
                      os_id="endeavouros")
        self.assertEqual({"WARN", "BLOCKER"}, set(kinds(report, allow_derivative=True)),
                         "allowing the derivative should turn its warning into a WARN and "
                         "leave the db.lck blocker a BLOCKER")

    def test_the_derivative_name_is_what_the_installer_prints(self):
        self.assertEqual("arch", preflight.derivative_name(fixture("arch-vanilla")))
        self.assertEqual("blackarch", preflight.derivative_name(fixture("blackarch")))
        self.assertEqual("derivative", preflight.derivative_name(fixture("endeavouros")))


class TheRealBlockersStayBlockers(unittest.TestCase):
    def test_a_machine_with_no_pacman_is_refused_even_if_it_says_arch(self):
        report = fixture("endeavouros")
        report.update(pacman="Missing or local database query failed", arch_based=False)
        self.assertIn("BLOCKER", kinds(report))
        self.assertTrue(any("does not look like an Arch machine" in text
                            for text in texts(report)))

    def test_the_package_lock_is_a_blocker_that_names_the_file(self):
        report = fixture("blocked-pacman-lock")
        self.assertEqual(["BLOCKER"], kinds(report))
        self.assertIn("/var/lib/pacman/db.lck", texts(report)[0])

    def test_fedora_on_the_arch_installer_names_the_other_installer(self):
        report = fixture("fedora")
        self.assertIn("BLOCKER", kinds(report))
        self.assertTrue(any("fedora_install.sh" in text for text in texts(report)))

    def test_a_machine_that_is_neither_is_refused_and_letting_derivatives_in_changes_nothing(self):
        report = fixture("debian")
        self.assertIn("BLOCKER", kinds(report, allow_derivative=True))
        self.assertTrue(any("neither Arch Linux nor Fedora" in text for text in texts(report)))


class AnOlderReportIsStillAnswered(unittest.TestCase):
    """A preflight.json written before this part has no `arch_based` key."""

    def test_a_blackarch_report_without_the_new_keys_is_recognised(self):
        report = fixture("blackarch")
        for key in ("arch_based", "gpu_vendor", "live_media", "pacman_repos"):
            report.pop(key, None)
        self.assertEqual([], preflight.findings(report))
        self.assertEqual("blackarch", preflight.derivative_name(report))

    def test_an_arch_report_without_the_new_keys_is_still_arch(self):
        report = fixture("arch-vanilla")
        for key in ("arch_based", "gpu_vendor", "live_media", "pacman_repos"):
            report.pop(key, None)
        self.assertEqual([], preflight.findings(report))


class TheStatusTableIsSixRows(unittest.TestCase):
    """The front end's first screen: one line per thing a person cares about."""

    LABELS = ["System", "Package manager", "Live session", "Graphics", "Network", "Free space"]

    def test_a_clean_arch_machine_is_six_ok_rows(self):
        rows = preflight.status_table(fixture("arch-vanilla"))
        self.assertEqual(self.LABELS, [label for label, _, _ in rows])
        self.assertEqual(["OK"] * 6, [state for _, state, _ in rows],
                         [row for row in rows if row[1] != "OK"])

    def test_a_derivative_is_a_warning_on_the_system_row(self):
        rows = dict((label, (state, text)) for label, state, text
                    in preflight.status_table(fixture("cachyos")))
        self.assertEqual("WARNING", rows["System"][0])
        self.assertIn("Arch-based derivative", rows["System"][1])

    def test_a_blocker_is_a_problem_on_the_row_it_belongs_to(self):
        for name, row in (("debian", "System"), ("arch-vanilla", "Package manager"),
                          ("fedora", "System")):
            with self.subTest(fixture=name):
                if name == "arch-vanilla":
                    report = fixture(name)
                    report.update(pacman="Missing or local database query failed")
                else:
                    report = fixture(name)
                rows = dict((label, state) for label, state, _ in
                            preflight.status_table(report))
                self.assertEqual("PROBLEM", rows[row])

    def test_a_held_lock_says_so_on_the_package_row(self):
        rows = dict((label, text) for label, _, text in
                    preflight.status_table(fixture("blocked-pacman-lock")))
        self.assertIn("db.lck", rows["Package manager"])

    def test_live_media_is_a_warning_that_says_what_is_lost(self):
        rows = dict((label, (state, text)) for label, state, text
                    in preflight.status_table(fixture("arch-live")))
        self.assertEqual("WARNING", rows["Live session"][0])
        self.assertIn("lost at reboot", rows["Live session"][1])
        self.assertEqual("WARNING", rows["Free space"][0],
                         "2 GiB of RAM-backed disk is worth a warning")

    def test_a_problem_row_and_a_blocker_finding_are_the_same_fact(self):
        for name in ("arch-vanilla", "blackarch", "endeavouros", "manjaro", "cachyos",
                     "arch-live", "debian", "fedora", "blocked-pacman-lock"):
            with self.subTest(fixture=name):
                report = fixture(name)
                blocked = any(kind == "BLOCKER" for kind, _ in preflight.findings(report))
                problem = "PROBLEM" in [state for _, state, _ in
                                        preflight.status_table(report)]
                self.assertEqual(blocked, problem,
                                 f"{name}: the table and the findings disagree")

    def test_the_nvidia_row_names_the_missing_module(self):
        report = fixture("arch-vanilla")
        report.update(nvidia=True, nvidia_module_loaded=False,
                      graphics_status="Detected", gpu_vendor="nvidia")
        rows = dict((label, (state, text)) for label, state, text
                    in preflight.status_table(report))
        self.assertEqual("WARNING", rows["Graphics"][0])
        self.assertIn("NVIDIA controller with no kernel module", rows["Graphics"][1])

    def test_a_loaded_module_is_not_a_warning(self):
        report = fixture("arch-vanilla")
        report.update(nvidia=True, nvidia_module_loaded=True,
                      graphics_status="Detected", gpu_vendor="nvidia")
        rows = dict((label, state) for label, state, _ in
                    preflight.status_table(report))
        self.assertEqual("OK", rows["Graphics"])


class TheCommandLineAnswersInTheSameWords(unittest.TestCase):
    #: The prose report prints every key it knows, so a fixture that is complete for
    #: the findings still needs the fields the printing loop reads.
    PRINTED = {"architecture": "x86_64", "cpu": "Example CPU", "memory": "MemTotal: 16 GB",
               "device": "Desktop (DMI reported)", "display_session": "tty",
               "desktop": "Unknown", "dnf": "Not found", "nvidia_driver": "Not applicable",
               "nvidia_packages": []}

    def complete(self, report):
        for key, value in self.PRINTED.items():
            report.setdefault(key, value)
        report.setdefault("graphics", ["00:02.0 VGA compatible controller [0300]: Example"])
        return report

    def run_main(self, argv, report):
        out = io.StringIO()
        with patch.object(preflight, "collect", return_value=self.complete(report)), \
                contextlib.redirect_stdout(out):
            status = preflight.main(argv)
        return status, out.getvalue()

    def test_status_prints_the_six_rows_and_exits_nonzero_only_on_a_problem(self):
        status, out = self.run_main(["--status"], fixture("arch-vanilla"))
        self.assertEqual(0, status)
        for label in TheStatusTableIsSixRows.LABELS:
            self.assertIn(label, out)
        status, out = self.run_main(["--status"], fixture("endeavouros"))
        self.assertEqual(0, status, "a derivative is a warning, so --status must exit 0")
        self.assertIn("WARNING", out)

    def test_allow_derivative_changes_the_exit_status_and_not_the_finding(self):
        status, out = self.run_main(["--blockers"], fixture("manjaro"))
        self.assertEqual(1, status, out)
        status, out = self.run_main(["--blockers", "--allow-derivative"], fixture("manjaro"))
        self.assertEqual(0, status, out)
        self.assertIn("WARN:", out)
        self.assertIn("Arch-based derivative", out)

    def test_a_blocked_machine_still_exits_one_with_allow_derivative(self):
        status, out = self.run_main(["--blockers", "--allow-derivative"],
                                    fixture("blocked-pacman-lock"))
        self.assertEqual(1, status, out)

    def test_the_prose_report_names_the_derivative_and_the_live_medium(self):
        _, out = self.run_main([], fixture("endeavouros"))
        self.assertIn("Derivative:", out)
        self.assertIn("--allow-derivative", out)
        _, out = self.run_main([], fixture("arch-live"))
        self.assertIn("Live session:", out)
        self.assertIn("lost at reboot", out)


if __name__ == "__main__":
    unittest.main()
