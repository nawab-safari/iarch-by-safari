#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The read-only report install.sh runs before its first privileged step.

The interesting half is not that the probes work -- they are reads of /proc, /sys
and four reporting commands -- but where the line sits between a blocker and a
warning. A blocker is a fact that makes the run certain to fail; anything that
needs a judgement this tool has no evidence for is a warning, and the tests below
pin both halves so the line cannot move by accident.
"""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('preflight', REPO / 'tools/preflight.py')
preflight = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preflight)

class PreflightTest(unittest.TestCase):
    def test_optional_commands_missing(self):
        with patch.object(preflight, 'command', return_value=None), patch.object(preflight.shutil, 'which', return_value=None):
            report = preflight.collect(network=True)
        self.assertEqual(report['graphics'], [])
        self.assertIn('Unknown', report['graphics_status'])
        self.assertIn('Unknown', report['network'])
        self.assertEqual(report['hyprland_command'], 'Not found')

    def test_nvidia_detected_without_assuming_driver(self):
        def fake(*args, **kwargs):
            return {'lspci': '01:00.0 VGA compatible controller: NVIDIA Device [10de:1234]',
                    'lscpu': 'Model name: Example CPU'}.get(args[0])
        with patch.object(preflight, 'command', side_effect=fake), patch.object(preflight.shutil, 'which', return_value=None):
            report = preflight.collect(network=False)
        self.assertTrue(report['nvidia'])
        self.assertEqual(report['nvidia_driver'], 'Not detected by nvidia-smi')
        self.assertEqual(report['cpu'], 'Example CPU')

    def test_derivative_not_supported(self):
        with patch.object(preflight, 'read', return_value='ID=endeavouros\nID_LIKE=arch\nPRETTY_NAME="EndeavourOS"'):
            info = preflight.os_info()
        self.assertEqual(info['ID'], 'endeavouros')
        self.assertEqual(info['ID_LIKE'], 'arch')


def report(**over):
    """A report of the shape collect() returns, with any field overridden."""
    base = {
        'os': 'Arch Linux', 'os_id': 'arch', 'official_arch': True,
        'architecture': 'x86_64', 'cpu': 'Example CPU', 'memory': 'MemTotal: 16 GB',
        'home_free_bytes': 40 * 1024 ** 3, 'root_free_bytes': 40 * 1024 ** 3,
        'device': 'Desktop (DMI reported)', 'graphics': [], 'graphics_status': 'Detected',
        'nvidia': False, 'nvidia_driver': 'Not applicable / unknown',
        'nvidia_module_loaded': False, 'nvidia_packages': [],
        'display_session': 'tty', 'desktop': '', 'hyprland_command': '/usr/bin/Hyprland',
        'pacman': 'Local package database readable', 'pacman_lock': False,
        'os_id': 'arch', 'distro_like': '', 'official_fedora': False, 'dnf': 'Not found',
        'sudo': 'Available', 'network': 'GitHub reachable', 'blackarch': False,
    }
    base.update(over)
    return base


class TheSecondFamilyIsAWholeAnswerAndNotASubtraction(unittest.TestCase):
    """Fedora is a supported machine, not an Arch check that failed.

    The report is about a machine, so the gate is per family: a Fedora machine
    must not be stopped by a pacman fact, and an Arch derivative must not be
    excused because it has an `ID_LIKE` of its own.
    """

    def fedora(self, **over):
        return report(os='Fedora Linux 41', os_id='fedora', distro_like='fedora',
                      official_arch=False, official_fedora=True, dnf='Available',
                      pacman='Missing or local database query failed', **over)

    def test_a_fedora_machine_is_not_blocked_by_the_arch_gate(self):
        self.assertEqual([], preflight.findings(self.fedora(), 'fedora'))

    def test_a_fedora_machine_asked_on_behalf_of_the_arch_installer_is_told_which(self):
        """Not "not Arch": the useful answer is the name of the installer that applies."""
        found = preflight.findings(self.fedora(), 'arch')
        self.assertIn('BLOCKER', [kind for kind, _ in found])
        self.assertTrue(any('fedora_install.sh' in text for _, text in found), found)

    def test_an_arch_machine_asked_on_behalf_of_the_fedora_installer_is_told_which(self):
        found = preflight.findings(report(), 'fedora')
        self.assertIn('BLOCKER', [kind for kind, _ in found])
        self.assertTrue(any('install.sh' in text for _, text in found), found)

    def test_fedora_without_dnf_is_a_blocker_that_names_dnf(self):
        fedora = self.fedora()
        fedora['dnf'] = 'Not found'
        found = preflight.findings(fedora, 'fedora')
        self.assertIn('BLOCKER', [kind for kind, _ in found])
        self.assertTrue(any('dnf' in text for _, text in found))

    def test_the_family_comes_from_id_then_id_like(self):
        cases = [
            ('arch', dict(os_id='arch', distro_like='')),
            ('arch', dict(os_id='endeavouros', distro_like='arch')),
            ('fedora', dict(os_id='fedora', distro_like='')),
            ('fedora', dict(os_id='nobara', distro_like='fedora')),
            ('other', dict(os_id='ubuntu', distro_like='debian')),
        ]
        for expected, fields in cases:
            with self.subTest(expected=expected, **fields):
                self.assertEqual(expected, preflight.family(report(**fields)))

    def test_an_end_of_input_and_a_missing_target_do_not_crash(self):
        """findings() is called by both installers and by a script nobody wrote yet."""
        self.assertIsInstance(preflight.findings(report()), list)
        self.assertIsInstance(preflight.findings(report(), 'fedora'), list)

    def test_a_derivative_of_arch_is_still_held_to_the_arch_gate(self):
        kinds = [kind for kind, _ in preflight.findings(
            report(os='EndeavourOS', os_id='endeavouros', distro_like='arch', official_arch=False))]
        self.assertIn('BLOCKER', kinds)

    def test_a_machine_that_is_neither_is_a_blocker_for_both_installers(self):
        """There is no installer here for Debian, and saying so is the whole answer."""
        debian = report(os='Debian', os_id='debian', distro_like='', official_arch=False,
                        pacman='Missing or local database query failed', dnf='Not found')
        for target in ('arch', 'fedora'):
            with self.subTest(target=target):
                kinds = [kind for kind, _ in preflight.findings(debian, target)]
                self.assertIn('BLOCKER', kinds)


class BlackArchIsTheOneDerivativeThisInstallerSupports(unittest.TestCase):
    """BlackArch is an Arch install with extra repositories, so it is not excluded.

    The gate exists to stop a machine whose package manager is not pacman, and a
    BlackArch machine's package manager is pacman. Refusing it was the bug: its own
    repositories sit in /etc/pacman.conf beside core and extra, and the same
    package names resolve. What changed here is the answer, not the gate -- every
    other derivative is still a blocker, and that is asserted below so this class
    cannot be satisfied by removing the check.
    """

    def test_a_blackarch_iso_reaches_the_arch_path(self):
        report_of_iso = report(os='BlackArch Linux', os_id='blackarch', official_arch=False,
                               blackarch=True, distro_like='arch')
        self.assertEqual('arch', preflight.family(report_of_iso))
        self.assertTrue(preflight.is_blackarch(report_of_iso))
        self.assertEqual([], preflight.findings(report_of_iso))

    def test_blackarch_repositories_added_to_arch_are_recognised(self):
        """The other way a machine becomes BlackArch: it was Arch first."""
        layered = report(official_arch=True, blackarch=True)
        self.assertTrue(preflight.is_blackarch(layered))
        self.assertEqual([], preflight.findings(layered))

    def test_the_other_derivatives_are_still_blocked(self):
        for os_id, name in (('endeavouros', 'EndeavourOS'), ('cachyos', 'CachyOS'),
                            ('manjaro', 'Manjaro Linux')):
            with self.subTest(derivative=name):
                kinds = [kind for kind, _ in preflight.findings(
                    report(os=name, os_id=os_id, official_arch=False, distro_like='arch'))]
                self.assertIn('BLOCKER', kinds,
                              f'{name} was let through; only BlackArch is supported')

    def printed_for(self, report_of_machine):
        buffer = io.StringIO()
        with patch.object(preflight, 'collect', return_value=report_of_machine), \
                contextlib.redirect_stdout(buffer):
            preflight.main([])
        return buffer.getvalue()

    def test_the_summary_says_blackarch_is_supported(self):
        """The summary is what a person reads first, so the answer is in it."""
        printed = self.printed_for(report(os='BlackArch Linux', os_id='blackarch',
                                          official_arch=False, blackarch=True))
        self.assertIn('BlackArch: supported', printed)

    def test_the_blocked_summary_says_which_derivative_is_the_exception(self):
        printed = self.printed_for(report(os='EndeavourOS', os_id='endeavouros',
                                          official_arch=False))
        self.assertIn('except BlackArch', printed,
                      'a blocked derivative user is told the exception exists, or the '
                      'message reads as a rule with no way to check it')

    def test_a_blackarch_report_without_the_key_is_read_from_its_id(self):
        """preflight.json written by an older build has no `blackarch` field."""
        older = report(os='BlackArch Linux', os_id='blackarch', official_arch=False)
        del older['blackarch']
        self.assertTrue(preflight.is_blackarch(older))
        self.assertEqual([], preflight.findings(older))

    def test_require_arch_accepts_blackarch_and_refuses_endeavouros(self):
        def exit_for(report_of_machine):
            with patch.object(preflight, 'collect', return_value=report_of_machine), \
                    contextlib.redirect_stdout(io.StringIO()):
                return preflight.main(['--require-arch'])
        self.assertEqual(0, exit_for(report(os='BlackArch Linux', os_id='blackarch',
                                            official_arch=False, blackarch=True)))
        self.assertEqual(1, exit_for(report(os='EndeavourOS', os_id='endeavouros',
                                            official_arch=False)))


class FindingsTest(unittest.TestCase):
    """What stops an install, what only warns, and why the two are not the same."""

    def kinds(self, **over):
        return [kind for kind, _ in preflight.findings(report(**over))]

    def texts(self, **over):
        return [text for _, text in preflight.findings(report(**over))]

    def test_a_machine_that_can_run_this_installer_has_nothing_to_report(self):
        self.assertEqual([], preflight.findings(report()))

    def test_a_derivative_is_a_blocker_and_not_a_warning(self):
        self.assertIn('BLOCKER', self.kinds(official_arch=False, os='EndeavourOS'))
        self.assertIn('EndeavourOS', self.texts(official_arch=False, os='EndeavourOS')[0])

    def test_a_held_pacman_lock_is_a_blocker_that_names_the_lock(self):
        texts = self.texts(pacman_lock=True)
        self.assertIn('BLOCKER', self.kinds(pacman_lock=True))
        self.assertTrue(any('/var/lib/pacman/db.lck' in text for text in texts),
                        'a blocker that does not name the file it found leaves a person '
                        'guessing which lock to look at')

    def test_no_pacman_is_a_blocker_and_a_failed_database_read_is_only_a_warning(self):
        self.assertIn('BLOCKER', self.kinds(pacman='Missing or local database query failed'))
        self.assertEqual(['WARN'], self.kinds(pacman='Local package database query failed'))

    def test_the_network_probe_warns_and_names_what_the_first_step_actually_fetches(self):
        kinds = self.kinds(network='GitHub check failed (network, DNS, proxy or policy)')
        texts = self.texts(network='GitHub check failed (network, DNS, proxy or policy)')
        self.assertEqual(['WARN'], kinds,
                         'a probe that reaches GitHub is not a probe of the two hosts the '
                         'first step needs, so it cannot refuse the run')
        for host in preflight.FIRST_STEP_NEEDS:
            self.assertIn(host, texts[0])

    def test_a_probe_that_never_ran_says_so_rather_than_staying_quiet(self):
        self.assertEqual(['WARN'], self.kinds(network='Unknown (curl not installed)'))

    def test_nvidia_without_a_module_warns_without_claiming_a_driver_change(self):
        texts = self.texts(nvidia=True, nvidia_module_loaded=False)
        self.assertEqual(['WARN'], self.kinds(nvidia=True, nvidia_module_loaded=False))
        self.assertIn('changes no driver', texts[0])

    def test_nvidia_with_its_module_loaded_has_nothing_to_say(self):
        self.assertEqual([], preflight.findings(report(nvidia=True, nvidia_module_loaded=True)))

    def test_missing_sudo_warns_because_the_installer_drops_privileges_with_it(self):
        self.assertIn('sudo -u', self.texts(sudo='Not found')[0])

    def test_no_free_space_floor_is_invented(self):
        """The report prints both free spaces; a threshold nobody measured would cry wolf."""
        tiny = 200 * 1024 ** 2
        self.assertEqual([], preflight.findings(report(root_free_bytes=tiny,
                                                       home_free_bytes=tiny)))

    def run_main(self, argv):
        """main() prints its findings; a test that lets them out is a noisy test."""
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = preflight.main(argv)
        return code, buffer.getvalue()

    def test_blockers_exits_one_on_a_blocker_and_zero_on_a_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            blocked = Path(tmp) / 'blocked.json'
            blocked.write_text(json.dumps(report(pacman_lock=True)), encoding='utf-8')
            warned = Path(tmp) / 'warned.json'
            warned.write_text(json.dumps(report(sudo='Not found')), encoding='utf-8')
            code, out = self.run_main(['--blockers', '--from-report', str(blocked)])
            self.assertEqual(1, code)
            self.assertIn('BLOCKER: /var/lib/pacman/db.lck', out)
            code, out = self.run_main(['--blockers', '--from-report', str(warned)])
            self.assertEqual(0, code, 'a warning alone must not stop an install')
            self.assertIn('WARN: sudo is not installed', out)

    def test_a_machine_with_nothing_to_say_says_that_rather_than_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            clean = Path(tmp) / 'clean.json'
            clean.write_text(json.dumps(report()), encoding='utf-8')
            code, out = self.run_main(['--blockers', '--from-report', str(clean)])
            self.assertEqual(0, code)
            self.assertIn('none', out, 'silence and a clean report are the same output, '
                                       'and only one of them can be told from a crash')

    def test_a_report_it_cannot_read_is_a_usage_error_not_a_blocker(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / 'nope.json'
            self.assertEqual(2, self.run_main(['--blockers', '--from-report', str(missing)])[0])

    def test_the_two_hosts_the_first_step_needs_are_the_two_the_installer_names(self):
        """A warning that names hosts the installer does not fetch from is decoration."""
        text = (REPO / 'install.sh').read_text(encoding='utf-8')
        for host in preflight.FIRST_STEP_NEEDS:
            self.assertIn(host, text)


if __name__ == '__main__':
    unittest.main()
