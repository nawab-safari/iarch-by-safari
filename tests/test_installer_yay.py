#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""prepare_yay is the run's one decision about how packages are installed.

The step is small and every branch of it changes what the rest of the run does, so
it is tested by running it rather than by reading it: a stub `install.sh` region
with `pacman`, `yay`, `makepkg` and `git` replaced by scripts that record what they
were asked to do. That is the only way to see the two things that matter here --
that a machine without yay is never stopped by the preference, and that a run that
asked for yay does not quietly fall back to pacman without saying so.

`preflight_family` is stubbed inside the harness because it reads the report
`tools/preflight.py` writes, which is a different test's subject.
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TEXT = (REPO / "install.sh").read_text(encoding="utf-8")

START = "#: The family tools/preflight.py read"
END = "# preflight_collect writes the report if this run has not written it yet"


def region() -> str:
    """The two functions, extracted with the anchors asserted rather than assumed."""
    assert START in TEXT, "the prepared-yay region's start anchor moved"
    assert END in TEXT, "the prepared-yay region's end anchor moved"
    start, stop = TEXT.index(START), TEXT.index(END)
    assert start < stop, "the anchors are the wrong way round"
    return TEXT[start:stop]


HARNESS = r"""
set -uo pipefail
ACTUAL_USER=tester
ACTUAL_USER_HOME="$TMP_HOME"
USE_YAY=$STUB_USE_YAY
REPO_DIR=$REPO_DIR_STUB
log() { printf '%s\n' "$*" >> "$STUB_LOG"; }
step_note() { log "note: $*"; }
step_skip() { log "skip: $*"; }
step_fail() { log "fail: $*"; }
packages_install() { log "packages_install: $*"; }
packages_use_yay() { log "packages_use_yay: $*"; return "${STUB_USE_YAY_RC:-0}"; }
region() { cat <<'REGION_EOF'
__REGION__
REGION_EOF
}
eval "$(region)"
# After the eval, not before: the region defines the real preflight_family, and a
# stub installed earlier would be overwritten by it.
preflight_family() { printf '%s\n' "$STUB_FAMILY"; }
prepare_yay
echo "rc=$?"
"""


class PrepareYay(unittest.TestCase):
    """One branch per case, each asserting the record the stubs wrote."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.bin, self.home = self.root / "bin", self.root / "home"
        self.bin.mkdir()
        self.home.mkdir()
        self.log = self.root / "calls.log"
        self.mock("id", '#!/bin/sh\ncase "$1" in -u) echo "${STUB_UID:-0}" ;; *) echo tester ;; esac\n')
        # sudo -u USER really runs the command, because the step's whole effect is the
        # command it hands to sudo; a sudo that only exits 0 would test nothing.
        self.mock("sudo", '#!/bin/sh\nwhile [ $# -gt 0 ]; do\n'
                          '  case "$1" in -u) shift 2 ;; -n) shift ;; *) break ;; esac\n'
                          'done\nexec "$@"\n')
        self.mock("pacman", '#!/bin/sh\nprintf "pacman %s\\n" "$*" >> "' + str(self.log) + '"\n')
        # A real `makepkg -si` leaves yay on PATH, so the stub does too unless a test
        # says otherwise. That is the difference the step checks for after the build.
        self.mock("makepkg", '#!/bin/sh\nprintf "makepkg %s\\n" "$*" >> "' + str(self.log) + '"\n'
                             'if [ "${STUB_MAKEPKG_FAIL:-0}" = 1 ]; then exit 1; fi\n'
                             'if [ "${STUB_MAKEPKG_INSTALLS:-1}" = 1 ]; then\n'
                             '  printf "#!/bin/sh\\nexit 0\\n" > "$STUB_BIN/yay"\n'
                             '  chmod +x "$STUB_BIN/yay"\n'
                             'fi\nexit 0\n')
        self.mock("git", '#!/bin/sh\nprintf "git %s\\n" "$*" >> "' + str(self.log) + '"\n'
                         'for last do :; done\nmkdir -p "$last"\n')

    def mock(self, name, script):
        path = self.bin / name
        path.write_text(script)
        path.chmod(0o755)

    def yay_installed(self):
        self.mock("yay", "#!/bin/sh\nexit 0\n")

    def run_step(self, family="arch", use_yay=0, **extra):
        env = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}",
                   TMPDIR=str(self.root), STUB_LOG=str(self.log),
                   STUB_FAMILY=family, STUB_USE_YAY=str(use_yay),
                   TMP_HOME=str(self.home), REPO_DIR_STUB=str(REPO), STUB_BIN=str(self.bin))
        env.update({key: str(value) for key, value in extra.items()})
        script = HARNESS.replace("__REGION__", region())
        result = subprocess.run(["bash", "-c", script], capture_output=True, text=True,
                                env=env, timeout=60)
        calls = self.log.read_text().splitlines() if self.log.exists() else []
        return result, calls

    def assertRan(self, calls, fragment):
        self.assertTrue(any(fragment in call for call in calls),
                        f"nothing logged {fragment!r}; the calls were: {calls}")

    def test_a_machine_without_yay_that_did_not_ask_for_it_is_told_and_left_alone(self):
        result, calls = self.run_step(use_yay=0)
        self.assertEqual(result.stdout.strip(), "rc=0", result.stderr)
        self.assertRan(calls, "skip:")
        self.assertFalse([call for call in calls if call.startswith("packages_")],
                         "a run that did not ask for yay changed the package path anyway")

    def test_yay_already_installed_stays_on_pacman_unless_asked(self):
        self.yay_installed()
        result, calls = self.run_step(use_yay=0)
        self.assertEqual(result.stdout.strip(), "rc=0", result.stderr)
        self.assertRan(calls, "stay on pacman")
        self.assertFalse([call for call in calls if call.startswith("packages_use_yay")])

    def test_asking_for_yay_builds_it_and_hands_over_the_repository_path(self):
        result, calls = self.run_step(use_yay=1)
        self.assertEqual(result.stdout.strip(), "rc=0", result.stderr + str(calls))
        # The build dependencies go through the library, not a bare pacman call.
        self.assertRan(calls, "packages_install: yay build dependencies base-devel git "
                              "python-setuptools python-wheel")
        self.assertRan(calls, "git clone --depth 1 https://aur.archlinux.org/yay.git")
        self.assertRan(calls, "makepkg -si --noconfirm")
        self.assertRan(calls, f"packages_use_yay: tester")
        self.assertRan(calls, "both go through yay")

    def test_blackarch_asks_for_yay_without_a_flag(self):
        """BlackArch is Arch plus a repository of AUR-built packages, so yay is its path."""
        result, calls = self.run_step(family="blackarch", use_yay=0)
        self.assertEqual(result.stdout.strip(), "rc=0", result.stderr + str(calls))
        self.assertRan(calls, "BlackArch:")
        self.assertRan(calls, "packages_use_yay: tester")
        self.assertRan(calls, "both go through yay")

    def test_a_failed_build_is_a_warning_and_the_run_continues_on_pacman(self):
        result, calls = self.run_step(use_yay=1, STUB_MAKEPKG_FAIL=1)
        self.assertEqual(result.stdout.strip(), "rc=1", result.stderr)
        self.assertRan(calls, "fail:")
        self.assertFalse([call for call in calls if call.startswith("packages_use_yay")],
                         "yay was handed the repository path after failing to build")

    def test_a_yay_that_builds_but_is_not_on_path_is_not_assumed(self):
        """makepkg succeeding is not the same as yay existing."""
        result, calls = self.run_step(use_yay=1, STUB_MAKEPKG_INSTALLS=0)
        self.assertEqual(result.stdout.strip(), "rc=1", result.stderr)
        self.assertRan(calls, "not on PATH")

    def test_a_refused_handover_falls_back_and_says_so(self):
        self.yay_installed()
        result, calls = self.run_step(use_yay=1, STUB_USE_YAY_RC=1)
        self.assertEqual(result.stdout.strip(), "rc=1", result.stderr)
        self.assertRan(calls, "fail: yay could not be used")

    def test_a_run_that_is_not_root_says_so_before_it_tries(self):
        self.mock("id", '#!/bin/sh\ncase "$1" in -u) echo 1000 ;; *) echo tester ;; esac\n')
        self.mock("sudo", "#!/bin/sh\nexit 1\n")
        result, calls = self.run_step(use_yay=1)
        self.assertEqual(result.stdout.strip(), "rc=1", result.stderr)
        self.assertRan(calls, "not root")
        self.assertFalse([call for call in calls if call.startswith("packages_install")],
                         "a non-root run still tried to install the build dependencies")


if __name__ == "__main__":
    unittest.main()
