#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The installer's front end, tested as a planner rather than as a drawing.

The wizard is a curses program, and a test that drives a curses program on a pty tests
the terminal as much as the program. So what is tested here is the part that decides
anything: the plan it writes from an answers file, the refusals it makes, the six-row
status table, the summary and Done screens as text, and the plain-text path a pipe
takes. The drawing -- arrow keys, checkboxes, the progress bar -- is exercised by
`tests/test_install_ui_curses.py`, which drives the screen functions against a fake
window and asserts what was put on it.

Two rules this file exists to keep:

* **The plan is the only output.** A front end that installs something is a second
  installer; every assertion here is about a JSON file or a string, never about a
  package, a service or a file under /etc.
* **A refusal is a sentence with the key in it.** An answers file with a typo, an NVIDIA
  answer the PCI bus contradicts, or a preset nobody wrote must produce a message that
  names what is wrong and exits 2 -- not a traceback, and never a plan that guesses.
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests" / "fixtures" / "preflight"
UI_PATH = REPO / "install_ui.py"

spec = importlib.util.spec_from_file_location("install_ui", UI_PATH)
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)

sys.path.insert(0, str(REPO))
from tools import preflight  # noqa: E402


def report(name: str) -> dict:
    raw = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    raw.pop("_why", None)
    for key, value in {"blackarch": False, "arch_based": False, "live_media": False,
                       "live_reasons": [], "gpu_vendor": "unknown",
                       "gpu_vendor_ambiguous": False, "pacman_repos": [],
                       "distro_like": "", "official_fedora": False, "dnf": "Not found",
                       "nvidia": False, "nvidia_module_loaded": False, "pacman_lock": False,
                       "sudo": "Available", "hyprland_command": "Not found",
                       "network": "GitHub reachable", "graphics_status": "Detected",
                       "graphics": ["00:02.0 VGA compatible controller [0300]: Example"]}.items():
        raw.setdefault(key, value)
    return raw


class ThePlanIsTheOnlyOutput(unittest.TestCase):
    """What the wizard may produce, and what it may not."""

    def test_a_default_plan_changes_nothing_that_is_not_a_default(self):
        plan = ui.default_plan()
        self.assertEqual(ui.PLAN_VERSION, plan["version"])
        self.assertEqual("recommended", plan["preset"])
        self.assertEqual([], plan["gaming"])
        self.assertFalse(plan["printer"])
        self.assertFalse(plan["bluetooth"])
        self.assertFalse(plan["allow_derivative"])

    def test_the_plan_never_names_a_package_the_installer_does_not_have(self):
        """Every value a plan can carry is a value install.sh's own menus offer."""
        installer = (REPO / "install.sh").read_text(encoding="utf-8")
        for key in ("gaming", "players"):
            for value in ui.GROUP_VALUES[key]:
                with self.subTest(group=key, value=value):
                    self.assertIn(value, installer,
                                  f"{value} is offered by the wizard and never named by "
                                  "install.sh, so a plan could ask for a package the "
                                  "installer has never installed")
        for value in ui.GROUP_VALUES["browser"]:
            if value != "skip":
                with self.subTest(browser=value):
                    self.assertIn(value, installer.lower())

    def test_the_written_plan_is_json_that_reads_back(self):
        with tempfile.TemporaryDirectory() as directory:
            path = ui.write_plan(Path(directory) / "install-plan.json", ui.default_plan())
            self.assertEqual(ui.default_plan(), ui.read_plan(path))
            self.assertEqual(1, list(path.parent.glob("install-plan.json*")).__len__(),
                             "the temporary file used for the atomic write was left behind")

    def test_a_plan_from_somewhere_else_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_text('{"preset": "recommended"}', encoding="utf-8")
            with self.assertRaises(ui.PlanError) as caught:
                ui.read_plan(path)
            self.assertIn("not a plan this installer wrote", str(caught.exception))


class AnswersBecomeAPlan(unittest.TestCase):
    def test_an_empty_answer_file_is_the_default_plan(self):
        """The one field that differs is the provenance: `/etc` was told, a file was not."""
        self.assertEqual(dict(ui.default_plan(), made_by="answers"),
                         ui.plan_from_answers({}))

    def test_each_preset_brings_its_own_set(self):
        recommended = ui.plan_from_answers({"preset": "recommended"})
        minimal = ui.plan_from_answers({"preset": "minimal"})
        custom = ui.plan_from_answers({"preset": "custom"})
        self.assertEqual("brave", recommended["browser"])
        self.assertTrue(recommended["optional_all"])
        self.assertEqual(["mpv"], recommended["players"])
        self.assertEqual("skip", minimal["browser"])
        self.assertFalse(minimal["optional_all"])
        self.assertEqual([], minimal["players"])
        self.assertEqual("none", minimal["audio"])
        self.assertEqual([], custom["players"],
                         "Custom started from the Recommended set, so its checkboxes were "
                         "already ticked before anybody ticked them")
        self.assertFalse(custom["optional_all"])

    def test_the_answers_file_syntax_is_key_equals_value_with_comments(self):
        answers = ui.parse_answers(
            "# what this machine is for\n"
            "preset = custom\n"
            "gaming = steam wine   # two of them\n"
            "printer = yes\n"
            "bluetooth=no\n"
            "\n")
        self.assertEqual("custom", answers["preset"])
        self.assertEqual(["steam", "wine"], answers["gaming"])
        self.assertIs(True, answers["printer"])
        self.assertIs(False, answers["bluetooth"])

    def test_json_answers_are_accepted_too(self):
        answers = ui.parse_answers('{"preset": "minimal", "gaming": ["wine"]}')
        self.assertEqual("minimal", answers["preset"])
        self.assertEqual(["wine"], answers["gaming"])

    def test_a_comma_separated_list_is_the_same_answer(self):
        self.assertEqual(["steam", "wine"],
                         ui.plan_from_answers({"preset": "custom",
                                               "gaming": "steam,wine"})["gaming"])

    def test_every_refusal_names_the_key_it_is_about(self):
        cases = (
            ({"preset": "everything"}, "preset"),
            ({"preset": "custom", "browser": "netscape"}, "browser"),
            ({"preset": "custom", "audio": "surround"}, "audio"),
            ({"preset": "custom", "players": ["vlc", "winamp"]}, "players"),
            ({"preset": "custom", "gaming": ["steam", "doom"]}, "gaming"),
        )
        for answers, key in cases:
            with self.subTest(answers=answers):
                with self.assertRaises(ui.PlanError) as caught:
                    ui.plan_from_answers(answers)
                self.assertIn(key, str(caught.exception))
                self.assertIn("not one of" if key in ("preset", "browser", "audio")
                              else "not on the list", str(caught.exception))

    def test_an_answers_line_without_an_equals_sign_says_which_line(self):
        with self.assertRaises(ui.PlanError) as caught:
            ui.parse_answers("preset=custom\nprinter\n")
        self.assertIn("line 2", str(caught.exception))


class TheNvidiaQuestionAnswersItself(unittest.TestCase):
    """The one question this part removed: the PCI bus already answered it."""

    def test_the_report_decides_when_the_answers_are_silent(self):
        self.assertTrue(ui.plan_from_answers({}, report("arch-vanilla"))["nvidia"] is False)
        self.assertTrue(ui.plan_from_answers({}, report("cachyos"))["nvidia"] is True)

    def test_a_yes_the_bus_contradicts_is_refused_rather_than_ignored(self):
        with self.assertRaises(ui.PlanError) as caught:
            ui.plan_from_answers({"nvidia": "yes"}, report("arch-vanilla"))
        self.assertIn("nvidia", str(caught.exception))
        self.assertIn("no NVIDIA controller", str(caught.exception))

    def test_a_detected_controller_is_on_without_being_asked(self):
        plan = ui.plan_from_answers({}, report("cachyos"))
        self.assertTrue(plan["nvidia"])


class ThePresetIsTheOnlyQuestionBeforeTheMenus(unittest.TestCase):
    def test_the_three_presets_are_the_three_the_screen_offers(self):
        self.assertEqual(["recommended", "minimal", "custom"], list(ui.PRESETS))
        self.assertEqual("Recommended", ui.PRESETS["recommended"]["label"])

    def test_custom_is_the_only_preset_with_menus_behind_it(self):
        custom = ui.GROUP_VALUES
        for key in ("gaming", "players"):
            self.assertTrue(custom[key], f"the Custom screen offers no {key}")
        recommended = ui.PRESETS["recommended"]
        self.assertEqual([], recommended["gaming"],
                         "Recommended installs gaming packages, which is the question a "
                         "preset exists to stop asking")


class TheChecksAreSixRowsInPlainText(unittest.TestCase):
    LABELS = ("System", "Package manager", "Live session", "Graphics", "Network",
              "Free space")

    def test_a_clean_machine_is_six_ok_rows_with_no_unusual_characters(self):
        lines = ui.status_lines(preflight.status_table(report("arch-vanilla")),
                                unicode_ok=False)
        self.assertEqual(6, len(lines))
        for line, label in zip(lines, self.LABELS):
            self.assertIn(label, line)
            self.assertIn("ok", line)
            self.assertTrue(all(ord(char) < 128 for char in line),
                            f"an ASCII terminal was given {line!r}")

    def test_a_derivative_is_a_warning_row_and_a_live_medium_is_another(self):
        derivative = " ".join(ui.status_lines(preflight.status_table(report("endeavouros")),
                                              unicode_ok=False))
        self.assertIn("warning", derivative)
        live = " ".join(ui.status_lines(preflight.status_table(report("arch-live")),
                                        unicode_ok=False))
        self.assertIn("live media", live)
        self.assertIn("lost at reboot", live)

    def test_the_columns_line_up_whatever_the_detail_is(self):
        """The state word starts in the same column on every row, or a table is a list."""
        rows = preflight.status_table(report("arch-vanilla"))
        lines = ui.status_lines(rows, unicode_ok=False)
        states = ("ok", "warning", "problem")
        starts = set()
        for line in lines:
            for state in states:
                if f" {state} " in line:
                    starts.add(line.index(f" {state} ") + 1)
                    break
        self.assertEqual(1, len(starts), f"the state column is ragged: {lines}")


class TheSummarySaysWhatWillNotHappen(unittest.TestCase):
    def test_the_summary_names_the_preset_and_every_group(self):
        text = "\n".join(ui.summary_lines(ui.default_plan(), report("arch-vanilla"),
                                          unicode_ok=False))
        self.assertIn("Preset: Recommended", text)
        for label in ("Browser", "Players", "Gaming", "Printer support", "Bluetooth",
                      "Audio", "NVIDIA flags"):
            self.assertIn(label, text)

    def test_what_it_will_not_do_is_spelled_out(self):
        plan = ui.plan_from_answers({"preset": "minimal"})
        text = "\n".join(ui.summary_lines(plan, report("arch-vanilla"), unicode_ok=False))
        self.assertIn("No gaming packages", text)
        self.assertIn("No printer support", text)
        self.assertIn("No browser", text)

    def test_the_promises_that_are_true_whatever_you_choose_are_listed(self):
        text = "\n".join(ui.summary_lines(ui.default_plan(), report("arch-vanilla"),
                                          unicode_ok=False))
        for promise in (".bak.<timestamp>", "--needed", "install manifest", "undo"):
            self.assertIn(promise, text)

    def test_the_summary_fits_eighty_columns(self):
        for plan in (ui.default_plan(), ui.plan_from_answers({"preset": "custom"})):
            for line in ui.summary_lines(plan, report("cachyos")):
                with self.subTest(line=line):
                    self.assertLessEqual(len(line), 80, line)

    def test_an_nvidia_machine_is_told_no_driver_is_installed(self):
        text = "\n".join(ui.summary_lines(ui.plan_from_answers({}, report("cachyos")),
                                          report("cachyos"), unicode_ok=False))
        self.assertIn("no driver is installed or changed", text)


class TheDoneScreenSaysHowToLogIn(unittest.TestCase):
    def test_it_names_the_paperwork_the_next_steps_and_the_login(self):
        with patch.dict(os.environ, {"IARCH_PRODUCT_NAME": "iArch by Safari"}):
            text = "\n".join(ui.done_lines("/home/u/.local/state/iarch/install-manifest.txt",
                                           "/home/u/.local/state/iarch",
                                           ui.default_plan(), ["/home/u/.config/hypr/hyprland.lua.bak.1"],
                                           unicode_ok=False))
        for expected in ("install-manifest.txt", "/home/u/.config/hypr/hyprland.lua.bak.1",
                         "systemctl reboot", "iArch by Safari", "iarch-theme apply",
                         "iarch-check.sh", "uninstall.sh"):
            self.assertIn(expected, text)

    def test_a_run_with_no_backups_says_so_instead_of_printing_nothing(self):
        text = "\n".join(ui.done_lines("/m", "/s", ui.default_plan(), unicode_ok=False))
        self.assertIn("Backups         none", text)


class NoColourMeansNoEscapeBytes(unittest.TestCase):
    def test_no_color_and_a_pipe_both_produce_plain_text(self):
        for environment, tty in (({"NO_COLOR": "1"}, True), ({}, False)):
            with self.subTest(environment=environment, tty=tty):
                stream = io.StringIO()
                stream.isatty = lambda: tty  # type: ignore[method-assign]
                with patch.dict(os.environ, environment, clear=False):
                    if not environment:
                        os.environ.pop("NO_COLOR", None)
                    self.assertEqual(("", "", "", ""), ui.colours(stream))

    def test_a_terminal_gets_colour_when_it_is_allowed(self):
        stream = io.StringIO()
        stream.isatty = lambda: True  # type: ignore[method-assign]
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NO_COLOR", None)
            ok, warn, problem, reset = ui.colours(stream)
        self.assertTrue(ok and warn and problem and reset)


class TheCommandLineChangesNothing(unittest.TestCase):
    def run_ui(self, *args, **kwargs):
        return subprocess.run([sys.executable, str(UI_PATH), *args], capture_output=True,
                              text=True, timeout=60, **kwargs)

    def test_status_prints_the_table_and_exits_by_it(self):
        result = self.run_ui("--status", "--report",
                             str(FIXTURES / "arch-vanilla.json"))
        self.assertEqual(0, result.returncode, result.stderr)
        for label in TheChecksAreSixRowsInPlainText.LABELS:
            self.assertIn(label, result.stdout)
        result = self.run_ui("--status", "--report", str(FIXTURES / "fedora.json"))
        self.assertEqual(1, result.returncode, result.stdout)

    def test_an_answers_file_writes_a_plan_and_prints_it(self):
        with tempfile.TemporaryDirectory() as directory:
            answers = Path(directory) / "answers.conf"
            answers.write_text("preset=minimal\nbrowser=firefox\n", encoding="utf-8")
            plan = Path(directory) / "plan.json"
            result = self.run_ui("--answers", str(answers), "--plan", str(plan),
                                 "--report", str(FIXTURES / "arch-vanilla.json"))
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertTrue(plan.is_file())
            written = json.loads(plan.read_text(encoding="utf-8"))
            self.assertEqual("minimal", written["preset"])
            self.assertEqual("firefox", written["browser"])
            self.assertIn("Plan written to", result.stdout)

    def test_stdin_answers_are_the_same_as_a_file(self):
        with tempfile.TemporaryDirectory() as directory:
            plan = Path(directory) / "plan.json"
            result = subprocess.run(
                [sys.executable, str(UI_PATH), "--answers", "-", "--plan", str(plan),
                 "--report", str(FIXTURES / "arch-vanilla.json")],
                input="preset=custom\ngaming=steam\n", capture_output=True, text=True,
                timeout=60)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual(["steam"],
                             json.loads(plan.read_text(encoding="utf-8"))["gaming"])

    def test_a_bad_answers_file_exits_two_with_a_sentence(self):
        with tempfile.TemporaryDirectory() as directory:
            answers = Path(directory) / "answers.conf"
            answers.write_text("browser=netscape\n", encoding="utf-8")
            result = self.run_ui("--answers", str(answers), "--report",
                                 str(FIXTURES / "arch-vanilla.json"),
                                 "--plan", str(Path(directory) / "plan.json"))
            self.assertEqual(2, result.returncode)
            self.assertIn("browser", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_a_machine_that_cannot_run_the_installer_is_refused_before_the_screen(self):
        result = self.run_ui("--report", str(FIXTURES / "debian.json"),
                             "--plan", "/tmp/should-not-exist.json")
        self.assertEqual(1, result.returncode)
        self.assertIn("cannot run the installer", result.stderr)
        self.assertFalse(Path("/tmp/should-not-exist.json").exists(),
                         "a refused machine still got a plan written")

    def test_the_program_has_no_way_to_install_anything(self):
        """The rule the rest of this file assumes: no subprocess, no package manager.

        Checked against the code with its docstrings and comments removed, because the
        screens *name* commands a person should type (`sudo systemctl reboot` is Done
        screen text) and naming a command is not running one.
        """
        import ast as ast_module
        tree = ast_module.parse(UI_PATH.read_text(encoding="utf-8"))
        literals = [node.value for node in ast_module.walk(tree)
                    if isinstance(node, ast_module.Constant) and isinstance(node.value, str)]
        imports = set()
        for node in ast_module.walk(tree):
            if isinstance(node, ast_module.Import):
                imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast_module.ImportFrom) and node.module:
                imports.add(node.module)
        self.assertNotIn("subprocess", imports, "the front end can run a command")
        self.assertNotIn("shutil", imports)
        runs = [text for text in literals
                if any(word in text for word in ("pacman -S", "systemctl enable",
                                                "systemctl start", "makepkg", "yay -S"))]
        self.assertEqual([], runs,
                         "a literal in the front end names a command that would change the "
                         "machine, so a future edit could run what this screen only prints")


if __name__ == "__main__":
    unittest.main()
