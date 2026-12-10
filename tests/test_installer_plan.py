#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The installer's half of the plan: reading it, refusing it, and the two questions.

`install_ui.py` writes a plan and `install.sh` acts on it. The interesting failures are
all in the acting, because the plan is a file a person can edit and the script runs as
root: a plan that names a package this installer does not know has to be refused, not
installed; a plan that says "custom, wine and mpv" has to produce exactly what a person
who answered that way produces; and a plan that says nothing at all has to produce the
Recommended install rather than an empty one.

These tests execute the installer's own functions out of the file, the way
`tests/test_installer_wizard.py` does, rather than re-implementing them.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install.sh"
TEXT = INSTALLER.read_text(encoding="utf-8")
FIXTURES = ROOT / "tests" / "fixtures" / "preflight"

#: One report the fixtures do not have: an Intel and an NVIDIA controller, which is the
#: only graphics answer the installer still has to ask about.
MIXED_GPU = dict(json.loads((FIXTURES / "arch-vanilla.json").read_text(encoding="utf-8")),
                 graphics=["00:02.0 VGA compatible controller: Intel Corporation HD 520",
                           "01:00.0 3D controller: NVIDIA Corporation GM107M"],
                 nvidia=True, gpu_vendor="mixed", gpu_vendor_ambiguous=True)


def function(name: str) -> str:
    """One whole shell function, closing brace included."""
    start = TEXT.index(f"{name}() {{\n")
    end = TEXT.index("\n}\n", start) + 3
    return TEXT[start:end]


#: The plan's own variable declarations, read from the installer so this harness and the
#: shipped program cannot disagree about a default.
PLAN_VARS = TEXT[TEXT.index("PLAN_FILE=''"):TEXT.index("# ask_the_questions is the whole")]

#: Everything a plan read needs, plus a `step_note` that is visible to the test.
HARNESS = """#!/usr/bin/env bash
set -uo pipefail
REPO_DIR=__REPO__
ACTUAL_USER=tester
ACTUAL_USER_HOME=__HOME__
ALL_OFF=''; BOLD=''
step_note() { printf '%s\\n' "$*" >&2; }
step_fail() { printf 'FAIL: %s\\n' "$*" >&2; }
preflight_collect() { printf '%s\\n' "$REPORT"; }
"""


def run(body: str, *, plan: dict | None = None, report: str = "arch-vanilla",
        answers: str = "", extra: str = "", extra_functions=()) -> tuple[int, str]:
    directory = Path(tempfile.mkdtemp(prefix="iarch-plan-"))
    try:
        script = directory / "harness.sh"
        if report == "arch-mixed-gpu":
            report_path = directory / "arch-mixed-gpu.json"
            report_path.write_text(json.dumps(MIXED_GPU, indent=2), encoding="utf-8")
        else:
            report_path = FIXTURES / f"{report}.json"
        plan_path = directory / "install-plan.json"
        if plan is not None:
            plan_path.write_text(json.dumps(plan, indent=2), encoding="utf-8")
        harness = (HARNESS.replace("__REPO__", str(ROOT))
                   .replace("__HOME__", str(directory)))
        source = (harness
                  + PLAN_VARS
                  + "ANSWERS_FILE=''; ASSUME_YES=0; PLAIN_UI=0; ALLOW_DERIVATIVE=0\n"
                  + "DEFAULT_INSTALL=0; CUSTOM_INSTALL=0; MINIMAL_INSTALL=0;\n"
                  + "BROWSER_CHOICE=0; AUDIO_MODE=easyeffects; AUDIO_VIDEO_PACKAGES=();\n"
                  + "OPTIONALPKG=(a b c); SELECTED_OPTIONAL_PACKAGES=();\n"
                  + "GAMING_SELECTED_PACKAGES=(); INSTALL_PRINTER_SUPPORT=0;\n"
                  + "INSTALL_BLUETOOTH_PACKAGES=0; INSTALL_VLC_PLUGINS_ALL=0;\n"
                  + "INSTALL_NVIDIA_OPTIONAL=0; ASSUME_YES=0; DEFAULT_INSTALL=0\n"
                  + "IARCH_PRODUCT_NAME='iArch by Safari'\n"
                  + "print_product_banner() { :; }\n"
                  + 'REPORT=%r\n' % str(report_path)
                  + 'PLAN_PATH=%r\n' % str(plan_path)
                  + "".join(function(name) for name in (
                      "report_field", "preflight_blockers", "preflight_derivatives",
                      "confirm_derivative", "confirm_live_media", "plan_answers",
                      "plan_path", "plan_validate", "plan_read", "prompt_optional_packages",
                      "prompt_browser_installation", "prompt_nvidia", "nvidia_default",
                      "read_answer", "append_unique_package"))
                  + "".join(function(name) for name in extra_functions)
                  + COMMON
                  + extra
                  + body)
        script.write_text(source, encoding="utf-8")
        completed = subprocess.run(["bash", str(script)], capture_output=True, text=True,
                                   input=answers, timeout=60,
                                   env={**os.environ, "HOME": str(directory)})
        return completed.returncode, completed.stdout + completed.stderr
    finally:
        subprocess.run(["rm", "-rf", str(directory)], check=False)


COMMON = (ROOT / "lib" / "iarch-common.sh").read_text(encoding="utf-8")

#: A plan as install_ui.py writes one. The keys are what the two programs agree about.
RECOMMENDED = {
    "version": 1, "preset": "recommended", "browser": "brave", "gaming": [],
    "players": ["mpv"], "optional_all": True, "printer": False, "bluetooth": False,
    "audio": "easyeffects", "vlc_plugins": False, "nvidia": False,
    "allow_derivative": False, "theme": "", "made_by": "defaults", "warnings": [],
}


def plan(**changes):
    return dict(RECOMMENDED, **changes)


class APlanIsDataAndIsReadAsData(unittest.TestCase):
    def test_a_plan_is_read_into_the_variables_the_questions_write(self):
        status, out = run('plan_read "$PLAN_PATH"\n'
                          'printf "preset=%s browser=%s audio=%s nvidia=%s\\n" '
                          '"$PLAN_PRESET" "$PLAN_BROWSER" "$PLAN_AUDIO_MODE" "$PLAN_NVIDIA"\n'
                          'printf "players=%s gaming=%s\\n" '
                          '"${PLAN_PLAYERS_SELECTED[*]}" "${PLAN_GAMING_SELECTED[*]}"\n',
                          plan=RECOMMENDED)
        self.assertEqual(0, status, out)
        self.assertIn("preset=recommended browser=brave audio=easyeffects nvidia=0", out)
        self.assertIn("players=mpv gaming=", out)

    def test_a_list_comes_back_as_an_array_and_not_as_one_word(self):
        status, out = run('plan_read "$PLAN_PATH"\n'
                          'printf "count=%s first=%s\\n" "${#PLAN_GAMING_SELECTED[@]}" '
                          '"${PLAN_GAMING_SELECTED[0]}"\n',
                          plan=plan(preset="custom", gaming=["steam", "wine"]))
        self.assertEqual(0, status, out)
        self.assertIn("count=2 first=steam", out)

    def test_a_plan_that_names_a_package_this_installer_does_not_have_is_refused(self):
        status, out = run('plan_read "$PLAN_PATH"\n', plan=plan(gaming=["vivaldi-launcher"]))
        self.assertEqual(2, status, "a plan naming an unknown package was accepted")
        self.assertIn("vivaldi-launcher", out)
        self.assertIn("does not install", out)

    def test_a_preset_that_does_not_exist_is_refused(self):
        status, out = run('plan_read "$PLAN_PATH"\n', plan=plan(preset="everything"))
        self.assertEqual(2, status)
        self.assertIn("everything", out)

    def test_a_browser_this_installer_does_not_install_is_refused(self):
        status, out = run('plan_read "$PLAN_PATH"\n', plan=plan(browser="netsurf"))
        self.assertEqual(2, status)
        self.assertIn("netsurf", out)

    def test_a_plan_from_a_different_version_is_refused(self):
        status, out = run('plan_read "$PLAN_PATH"\n', plan=plan(version=2))
        self.assertEqual(2, status)
        self.assertIn("not a plan this installer wrote", out)

    def test_a_plan_is_never_sourced_as_shell(self):
        """The values are quoted, so a plan cannot carry a command into the install."""
        hostile = plan(theme='$(touch /tmp/iarch-should-not-exist)')
        status, out = run('plan_read "$PLAN_PATH"\n'
                          'printf "theme=%s\\n" "$PLAN_THEME"\n', plan=hostile)
        self.assertEqual(0, status, out)
        self.assertIn("theme=$(touch /tmp/iarch-should-not-exist)", out,
                      "the plan's text was executed instead of read")
        self.assertFalse(Path("/tmp/iarch-should-not-exist").exists())

    def test_a_missing_plan_is_a_failure_and_not_an_empty_one(self):
        status, out = run('if plan_read /nonexistent/plan.json; then echo read; else '
                          'echo missing; fi\n')
        self.assertEqual(0, status, out)
        self.assertIn("missing", out, "a plan that is not there was reported as read")


class TheQuestionsAnswerThemselvesWhenThereIsAPlan(unittest.TestCase):
    def test_the_browser_question_takes_the_plans_browser(self):
        status, out = run('plan_read "$PLAN_PATH"\nprompt_browser_installation\n'
                          'printf "choice=%s\\n" "$BROWSER_CHOICE"\n',
                          plan=plan(browser="firefox"))
        self.assertEqual(0, status, out)
        self.assertIn("choice=4", out, "the plan's browser was not the one chosen")

    def test_a_plan_that_skips_the_browser_chooses_the_skip_branch(self):
        status, out = run('plan_read "$PLAN_PATH"\nprompt_browser_installation\n'
                          'printf "choice=%s\\n" "$BROWSER_CHOICE"\n',
                          plan=plan(browser="skip"))
        self.assertEqual(0, status, out)
        self.assertIn("choice=6", out)

    def test_the_optional_packages_question_takes_the_plans_answer(self):
        status, out = run('OPTIONALPKG=(a b c)\nplan_read "$PLAN_PATH"\nprompt_optional_packages\n'
                          'printf "selected=%s\\n" "${SELECTED_OPTIONAL_PACKAGES[*]}"\n',
                          plan=plan(optional_all=False))
        self.assertEqual(0, status, out)
        self.assertIn("selected=\n", out + "\n",
                      "a plan that asks for no optional apps selected some")

    def test_the_optional_packages_question_still_installs_luajit_with_them(self):
        status, out = run('OPTIONALPKG=(a b c)\nplan_read "$PLAN_PATH"\nprompt_optional_packages\n'
                          'printf "selected=%s\\n" "${SELECTED_OPTIONAL_PACKAGES[*]}"\n',
                          plan=plan(optional_all=True))
        self.assertEqual(0, status, out)
        self.assertIn("a b c luajit", out)


class TheNvidiaQuestionAnswersItself(unittest.TestCase):
    def test_a_machine_with_no_nvidia_card_is_never_asked(self):
        """The report read the PCI bus; asking again is the useless question."""
        status, out = run('DEFAULT_INSTALL=0; CUSTOM_INSTALL=0\n'
                          'prompt_nvidia 2>/dev/null || true\n', report="arch-vanilla")
        self.assertEqual(0, status, out)
        self.assertNotIn("Are you using an Nvidia GPU", out,
                         "the installer asked a question its own report had answered")

    def test_an_ambiguous_machine_is_still_asked(self):
        """Two vendors on the bus is the one case the report cannot answer."""
        status, out = run('DEFAULT_INSTALL=0; CUSTOM_INSTALL=0\n'
                          'prompt_nvidia\n', report="arch-mixed-gpu")
        self.assertEqual(0, status, out)
        self.assertIn("Are you using an Nvidia GPU", out,
                      "a machine with two GPU vendors was answered from a guess")


class ADerivativeIsAWarningAndAQuestion(unittest.TestCase):
    DERIVATIVE = "endeavouros"

    def blocker_lines(self, report, allow=""):
        body = ('preflight_blockers\n')
        status, out = run(body, report=report)
        return out

    def test_a_derivative_is_not_a_blocker(self):
        """BlackArch, EndeavourOS, Manjaro and CachyOS install from the same repos."""
        for report in ("endeavouros", "manjaro", "cachyos", "blackarch"):
            with self.subTest(report=report):
                status, out = run('preflight_blockers\n', report=report)
                self.assertEqual(0, status, out)
                self.assertNotIn("derivative", out.lower(),
                                 f"{report} was reported as a blocker")

    def test_a_real_blocker_is_still_a_blocker_on_a_derivative(self):
        status, out = run('preflight_blockers\n', report="blocked-pacman-lock")
        self.assertIn("db.lck", out, "a locked database was forgiven because of the distro")

    def test_the_derivative_question_names_what_is_unverified(self):
        status, out = run('preflight_derivatives\n', report=self.DERIVATIVE)
        self.assertEqual(0, status, out)
        self.assertIn("unverified", out)
        self.assertIn("Arch repositories", out)

    def test_allow_derivative_is_the_same_yes_without_the_prompt(self):
        status, out = run('ALLOW_DERIVATIVE=1\nconfirm_derivative\n'
                          'printf "accepted=%s\\n" "$?"\n', report=self.DERIVATIVE)
        self.assertEqual(0, status, out)
        self.assertIn("accepted=0", out)
        self.assertNotIn("Continue on this Arch-based derivative", out)

    def test_a_run_that_cannot_ask_does_not_assume_yes(self):
        status, out = run('ASSUME_YES=1\nif confirm_derivative; then echo accepted; '
                          'else echo refused; fi\n', report=self.DERIVATIVE)
        self.assertEqual(0, status, out)
        self.assertIn("refused", out,
                      "--yes accepted a derivative nobody said yes to")
        self.assertIn("--allow-derivative", out, "the refusal does not name the way past it")


class ALiveSessionOffersThreeAnswers(unittest.TestCase):
    def test_the_default_is_to_stop(self):
        status, out = run('confirm_live_media\n', report="arch-live", answers="\n")
        self.assertEqual(0, status, out)
        self.assertIn("Cancelled. Nothing was changed.", out,
                      "an empty answer to the live-session question started an install "
                      "into RAM")

    def test_preflight_only_prints_the_report_and_stops(self):
        status, out = run('confirm_live_media\n', report="arch-live", answers="2\n")
        self.assertEqual(0, status, out)
        self.assertIn("Nothing was changed.", out)

    def test_an_installed_system_is_not_asked_anything(self):
        status, out = run('confirm_live_media\nprintf "asked\\n"\n', report="arch-vanilla")
        self.assertEqual(0, status, out)
        self.assertNotIn("live session", out.lower())




class TheWholeRunTakesItsAnswersFromAFile(unittest.TestCase):
    """`--answers` through the real argument parser, ending at the real plan reader.

    The steps after the Preflight one install packages, so this drives the run to the
    point where the plan has been read and then stops: what is asserted is the plan the
    installer holds, which is the whole of what a file is for.
    """

    def run_installer(self, args, answers_text=None):
        """The real argument parser and the real plan path, with the machine stubbed.

        The machine facts are stubs because this test is about the plan, not about the
        host it runs on: `/etc/pacman.conf` does not exist on the machine running the
        suite, and the elevation block would hand a copy of the installer to root. What
        is *not* stubbed is everything between the two: `--answers` parsing, plan
        validation, the writing of the plan by install_ui.py, and the read back into
        the variables the questions write.
        """
        directory = Path(tempfile.mkdtemp(prefix="iarch-run-"))
        temp_plan = directory / "install-plan.json"
        if answers_text is not None:
            (directory / "answers").write_text(answers_text, encoding="utf-8")
        body = TEXT[:TEXT.index("# --- Main Installation Flow ---")]
        # The host's own facts are replaced, not faked: this sandbox has no pacman and no
        # Arch release file, and the elevation block would otherwise hand the copy to
        # sudo. Everything below these lines -- the arguments, the answers file, the plan
        # install_ui.py writes, and the read back of it -- is the shipped code.
        body = (body
                .replace('[ "$(id -u)" -ne 0 ]', '[ 0 -ne 0 ]')
                .replace('[ ! -f /etc/pacman.conf ]', '[ 1 -eq 2 ]')
                .replace('ACTUAL_USER=$(logname 2>/dev/null)',
                         'ACTUAL_USER=$(id -un 2>/dev/null)'))
        script = directory / "install.sh"
        # The machine this suite runs on is Debian, so the real report refuses it -- which
        # is the behaviour tools/preflight.py's own tests cover. What is under test here
        # is the step *after* the refusal: reading the arguments, writing the plan from
        # whatever the run was told, and reading it back.
        script.write_text(body + textwrap.dedent("""
            preflight_status_table() { :; }
            preflight_blockers() { return 0; }
            preflight_derivatives() { return 0; }
            choose_how_to_answer
            printf 'loaded=%s\\n' "$PLAN_LOADED"
            printf 'plan=%s\\n' "$PLAN_FILE"
            printf 'preset=%s browser=%s audio=%s gaming=%s\\n' \\
                "$PLAN_PRESET" "$PLAN_BROWSER" "$PLAN_AUDIO_MODE" "${PLAN_GAMING_SELECTED[*]}"
            printf 'printer=%s optional=%s nvidia=%s\\n' \\
                "$PLAN_PRINTER" "$PLAN_OPTIONAL_ALL" "$PLAN_NVIDIA"
            """), encoding="utf-8")
        for name in ("tools", "lib", "branding", ".config"):
            (directory / name).symlink_to(ROOT / name)
        (directory / "install_ui.py").symlink_to(ROOT / "install_ui.py")
        extra = list(args)
        if answers_text is not None:
            extra = [part.replace("ANSWERS", str(directory / "answers")) for part in extra]
        # A pty, because a real run has a terminal and the installer refuses a pipe
        # without --yes. This is the same technique tests/test_installer_wizard.py uses
        # for its prompts, and it means the run under test is the shipped one.
        master, slave = os.openpty()
        try:
            process = subprocess.Popen(["bash", str(script)] + extra, stdin=slave,
                                       stdout=slave, stderr=slave,
                                       env={**os.environ, "HOME": str(directory),
                                            "TERM": "dumb"}, start_new_session=True)
            os.close(slave)
            chunks = []
            while True:
                try:
                    chunk = os.read(master, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                chunks.append(chunk.decode("utf-8", "replace"))
            status = process.wait(timeout=120)
        finally:
            os.close(master)
        return status, "".join(chunks), temp_plan

    def test_a_file_answers_the_questions_and_the_run_reads_a_plan(self):
        status, out, _ = self.run_installer(
            ["--answers", "ANSWERS"],
            "preset=custom\nbrowser=firefox\naudio=dolby\ngaming=wine steam\n"
            "printer=yes\noptional_all=no\n")
        self.assertEqual(0, status, out)
        self.assertIn("preset=custom browser=firefox audio=dolby gaming=wine steam", out)
        self.assertIn("printer=1 optional=0", out)

    def test_a_bad_file_is_refused_with_exit_two_and_no_plan(self):
        status, out, plan = self.run_installer(["--answers", "ANSWERS"], "preset=nonsense\n")
        self.assertEqual(2, status, out)
        self.assertFalse(plan.exists(), "a refused answers file still wrote a plan")
        self.assertIn("preset", out, "the refusal does not name the key that was wrong")

    def test_yes_and_answers_together_are_refused_before_anything_runs(self):
        status, out, _ = self.run_installer(["--yes", "--answers", "ANSWERS"], "preset=custom\n")
        self.assertEqual(2, status, out)
        self.assertIn("answer the same questions", out)


if __name__ == "__main__":
    unittest.main()


class TheThreePresetsChooseWhatTheySayTheyChoose(unittest.TestCase):
    """Minimal stops, Recommended asks nothing, Custom asks everything.

    Run against the questionnaire itself: the preset answer is typed in, and what the
    run ends up holding is read out. A Minimal run that fell through to the package
    menus would install nothing extra -- but it would still ask, which is the failure
    this part exists to remove.
    """

    def questionnaire(self, answers, plan_extra=""):
        extra = ""
        body = (plan_extra +
                "ask_the_questions\n"
                "printf 'preset=%s/%s audio=%s browser=%s\n' "
                "\"$DEFAULT_INSTALL\" \"$MINIMAL_INSTALL\" \"$AUDIO_MODE\" \"$BROWSER_CHOICE\"\n"
                "printf 'players=%s optional=%s printer=%s bluetooth=%s gaming=%s\n' "
                "\"${AUDIO_VIDEO_PACKAGES[*]}\" \"${SELECTED_OPTIONAL_PACKAGES[*]}\" "
                "\"$INSTALL_PRINTER_SUPPORT\" \"$INSTALL_BLUETOOTH_PACKAGES\" "
                "\"${GAMING_SELECTED_PACKAGES[*]}\"\n")
        return run(body, extra=extra, answers=answers,
                   extra_functions=("ask_package_groups", "ask_the_questions"))

    def test_minimal_stops_before_the_menus(self):
        status, out = self.questionnaire("y\nn\n2\n")
        self.assertEqual(0, status, out)
        self.assertIn("minimal", out.lower())
        self.assertIn("preset=0/1 audio=none browser=6", out)
        self.assertIn("players= optional= printer=0 bluetooth=0 gaming=", out)
        # One preset question and the NVIDIA one; nothing about packages was asked.
        self.assertNotIn("Gaming Packages (select one or more)", out)
        self.assertNotIn("Audio/Video Players", out)
        self.assertNotIn("Which browser would you like to install", out)

    def test_recommended_installs_the_set_it_names(self):
        status, out = self.questionnaire("y\nn\n1\n")
        self.assertEqual(0, status, out)
        self.assertIn("preset=1/0 audio=easyeffects browser=2", out)
        self.assertIn("players=mpv", out)
        self.assertIn("luajit", out.split("optional=")[1].split(" printer=")[0],
                      "Recommended installs every optional app")
        self.assertNotIn("Which browser would you like to install", out,
                         "Recommended said it installs a browser, so it does not ask which")

    def test_custom_asks_every_group_and_honours_the_answers(self):
        # install now, no NVIDIA, preset=Custom, printer yes, no gaming packages,
        # no Bluetooth, EasyEffects, mpv, no optional apps, browser Vivaldi.
        status, out = self.questionnaire("y\nn\n3\ny\n0\nn\n1\n1\n0\n1\n")
        self.assertEqual(0, status, out)
        self.assertIn("preset=0/0 audio=easyeffects browser=1", out)
        self.assertIn("players=mpv optional= printer=1 bluetooth=0 gaming=", out)
        self.assertIn("Gaming Packages (select one or more)", out,
                      "Custom is the preset that shows the menus")
