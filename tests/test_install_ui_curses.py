#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The wizard's screens, driven against a fake window.

`curses.wrapper` opens a real terminal, so a test that used it would be a test of the
terminal. These tests replace the window with an object that records every string put on
it and answers `getch` from a scripted list of keys. That is enough to prove the things
a screenshot would: that the check table is on the first screen, that a derivative asks
and a live medium offers three answers, that the preset screen defaults to Recommended,
that space toggles a checkbox and that the Custom screen is the only one with the package
menus, and that the progress bar is a bar at 0%, 50% and 100% in ASCII as well as in
unicode.

The curses module is imported for its key constants only; no screen is ever opened.
"""
from __future__ import annotations

import curses
import importlib.util
import json
import os
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests" / "fixtures" / "preflight"

spec = importlib.util.spec_from_file_location("install_ui", REPO / "install_ui.py")
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)


class FakeWindow:
    """Enough of a curses window: a size, a place for strings, and scripted keys."""

    def __init__(self, keys=(), height=24, width=80):
        self.keys = list(keys)
        self.height, self.width = height, width
        self.written = []
        self.attributes = []

    def getmaxyx(self):
        return self.height, self.width

    def addnstr(self, row, column, text, width, attribute=0):
        self.written.append((row, column, text, width))
        self.attributes.append(attribute)

    def erase(self):
        self.written.append("<erase>")

    def refresh(self):
        self.written.append("<refresh>")

    def keypad(self, enabled):
        pass

    def getch(self):
        if not self.keys:
            raise AssertionError("the screen asked for a key nothing scripted")
        return self.keys.pop(0)

    def text(self):
        return "\n".join(item[2] for item in self.written if isinstance(item, tuple))

    def grid(self):
        cells = [[" " for _ in range(self.width)] for _ in range(self.height)]
        for item in self.written:
            if not isinstance(item, tuple):
                continue
            row, column, text, count = item
            if not (0 <= row < self.height):
                continue
            for offset, char in enumerate(text[:count]):
                if 0 <= column + offset < self.width:
                    cells[row][column + offset] = char
        return ["".join(row).rstrip() for row in cells]


def report(name):
    raw = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    raw.pop("_why", None)
    for key, value in {"blackarch": False, "arch_based": False, "live_media": False,
                       "live_reasons": [], "gpu_vendor": "unknown",
                       "gpu_vendor_ambiguous": False, "pacman_repos": [],
                       "distro_like": "", "official_fedora": False, "dnf": "Not found",
                       "nvidia": False, "nvidia_module_loaded": False, "pacman_lock": False,
                       "sudo": "Available", "hyprland_command": "Not found",
                       "network": "GitHub reachable", "graphics_status": "Detected"}.items():
        raw.setdefault(key, value)
    return raw


class EveryScreenIsCursesSafe(unittest.TestCase):
    def test_ascii_unicode_and_no_color_golden_grids(self):
        fixture_dir = REPO / "tests" / "fixtures" / "install_ui"
        for height, width in ((24, 80), (30, 100)):
            for unicode_ok in (False, True):
                variant = "unicode" if unicode_ok else "ascii"
                name = f"{width}x{height}-{variant}-nocolor.txt"
                window = FakeWindow(height=height, width=width)
                with patch.object(ui, "has_unicode", return_value=unicode_ok), \
                     patch.object(ui.curses, "has_colors", return_value=False), \
                     patch.dict(os.environ, {"NO_COLOR": "1"}):
                    ui._screen(window, None, " Summary and confirm ",
                               ["  Preflight passed", "  Bluetooth support: unchanged"],
                               "Enter continue   q cancel")
                actual = "\n".join(window.grid()) + "\n"
                expected = (fixture_dir / name).read_text(encoding="utf-8")
                self.assertEqual(expected, actual, f"terminal snapshot drift: {name}")

    def test_centered_card_fits_80x24_and_100x30_with_ascii_and_unicode(self):
        for height, width in ((24, 80), (30, 100)):
            for unicode_ok in (False, True):
                with self.subTest(size=(width, height), unicode=unicode_ok):
                    window = FakeWindow(height=height, width=width)
                    with patch.object(ui, "has_unicode", return_value=unicode_ok):
                        ui._screen(window, None, " Sessions and themes ",
                                   ["  " + "A useful detail " * 8, "  Choose a session"],
                                   "Enter select   q leave")
                    grid = window.grid()
                    visible = [line for line in grid if line.strip()]
                    self.assertTrue(visible)
                    self.assertTrue(all(len(line) <= width for line in grid))
                    left_edges = [line.index("┌" if unicode_ok else "+") for line in grid
                                  if ("┌" if unicode_ok else "+") in line]
                    self.assertTrue(left_edges)
                    self.assertEqual(left_edges[0], (width - min(100, width - 4)) // 2)
                    self.assertNotIn("\\x1b", "\\n".join(grid))

    def test_long_content_wraps_without_losing_its_last_words(self):
        window = FakeWindow(height=24, width=80)
        sentence = "Review this long recovery instruction carefully and preserve the final detail."
        ui._screen(window, None, " Summary ", [sentence], "Enter")
        rendered = " ".join(window.grid())
        for word in sentence.split():
            self.assertIn(word, rendered)

    def test_narrow_terminal_shows_minimum_size_notice_without_out_of_bounds_writes(self):
        window = FakeWindow(height=18, width=50)
        ui._screen(window, None, " Welcome ", [], "Enter")
        self.assertIn("enlarge the window", window.text())
        draws = [item for item in window.written if isinstance(item, tuple)]
        self.assertTrue(all(0 <= row < 18 and column + count <= 50
                            for row, column, _, count in draws))

    def test_resize_event_redraws_without_selecting_an_option(self):
        window = FakeWindow(keys=[getattr(curses, "KEY_RESIZE", -999), 10])
        self.assertEqual(0, ui._choose(window, " Choose ", [("Install", "go")]))
        self.assertGreaterEqual(window.text().count("Install"), 2)

    def test_color_emphasis_is_curses_attributes_not_escape_text(self):
        window = FakeWindow(height=24, width=80)
        os.environ.pop("NO_COLOR", None)
        with (patch.object(ui.curses, "has_colors", return_value=True),
              patch.object(ui.curses, "start_color"),
              patch.object(ui.curses, "use_default_colors"),
              patch.object(ui.curses, "init_pair"),
              patch.object(ui.curses, "color_pair", side_effect=lambda pair: pair << 8)):
            ui._screen(window, None, " Welcome ", ["warning: read only", "error: blocked"], "Enter")
        self.assertIn(3 << 8, window.attributes)
        self.assertIn(4 << 8, window.attributes)
        self.assertNotIn("\x1b", window.text())

    def test_rendered_screen_strings_never_contain_terminal_escape_sequences(self):
        rows = [("System", "OK", "BlackArch Linux (Arch-based)"),
                ("Package manager", "OK", "ready")]
        plan = ui.default_plan()
        text_outputs = ["\n".join(ui.status_lines(rows)),
                        "\n".join(ui.summary_lines(plan, {})),
                        "\n".join(ui.done_lines("manifest", "state", plan))]
        window = FakeWindow(keys=[10])
        ui._choose(window, " Welcome ", [("Continue", "go")])
        text_outputs.append(window.text())
        window = FakeWindow(keys=[10])
        ui._checkboxes(window, " Sessions and themes ", ui.GROUPS, {})
        text_outputs.append(window.text())
        window = FakeWindow(keys=[ord("l")])
        ui._progress(window, 1, 5, "Preflight", ["ready"])
        text_outputs.append(window.text())
        for rendered in text_outputs:
            self.assertNotIn("\x1b", rendered)
            self.assertNotIn("^[", rendered)


class TheSingleChoiceScreen(unittest.TestCase):
    OPTIONS = [("Recommended", "the session"), ("Minimal", "the session only"),
               ("Custom", "choose every group")]

    def test_the_first_option_is_selected_and_enter_takes_it(self):
        window = FakeWindow(keys=[10])
        self.assertEqual(0, ui._choose(window, " Choose a preset ", self.OPTIONS))
        self.assertTrue(any(marker in window.text() for marker in ("▸ Recommended", "> Recommended")))

    def test_arrows_and_j_and_k_move_the_selection_and_wrap(self):
        for keys, expected in (([curses.KEY_DOWN, 10], 1), ([ord("j"), ord("j"), 10], 2),
                               ([curses.KEY_UP, 10], 2), ([ord("k"), 10], 2)):
            with self.subTest(keys=keys):
                window = FakeWindow(keys=keys)
                self.assertEqual(expected, ui._choose(window, " t ", self.OPTIONS))

    def test_q_and_escape_require_confirmation_before_leaving(self):
        for key in (ord("q"), 27):
            with self.subTest(key=key):
                window = FakeWindow(keys=[key, 10])
                self.assertIsNone(ui._choose(window, " t ", self.OPTIONS))
                self.assertTrue(any(marker in window.text() for marker in ("▸ Leave", "> Leave")))
                self.assertIn("Keep going", window.text())

    def test_quit_confirmation_can_return_to_the_current_screen(self):
        window = FakeWindow(keys=[ord("q"), curses.KEY_DOWN, 10, 10])
        self.assertEqual(0, ui._choose(window, " t ", self.OPTIONS))

    def test_quit_confirmation_q_returns_to_the_current_choice(self):
        window = FakeWindow(keys=[ord("q"), ord("q"), 10])
        self.assertEqual(0, ui._choose(window, " t ", self.OPTIONS))

    def test_question_mark_opens_help_then_returns_to_the_choice(self):
        window = FakeWindow(keys=[ord("?"), 10, curses.KEY_DOWN, 10])
        self.assertEqual(1, ui._choose(window, " t ", self.OPTIONS))
        self.assertIn("Move with Up/Down", window.text())

    def test_the_footer_says_which_keys_work(self):
        window = FakeWindow(keys=[10])
        ui._choose(window, " Choose ", self.OPTIONS)
        footer = [item[2] for item in window.written if isinstance(item, tuple) and "up/down" in item[2]][-1]
        for phrase in ("up/down", "Enter", "q"):
            self.assertIn(phrase, footer)

    def test_the_screen_fits_a_twenty_four_row_window(self):
        window = FakeWindow(keys=[10])
        ui._choose(window, " Choose ", self.OPTIONS, blurb=[str(number) for number in range(20)])
        self.assertTrue(all(0 <= row < 24 for row, *_ in window.written if isinstance(row, int)))


class TheCheckboxScreen(unittest.TestCase):
    GROUPS = ui.GROUPS

    def test_space_toggles_the_row_under_the_cursor(self):
        window = FakeWindow(keys=[ord(" "), 10])
        chosen = ui._checkboxes(window, " Custom ", self.GROUPS, {})
        self.assertIn("classic", chosen.get("sessions", set()))
        self.assertIn("[x] Classic", window.text(), "the box did not fill in")

    def test_space_twice_takes_it_back(self):
        window = FakeWindow(keys=[ord(" "), ord(" "), 10])
        chosen = ui._checkboxes(window, " Custom ", self.GROUPS, {})
        self.assertNotIn("classic", chosen.get("sessions", set()))

    def test_the_cursor_skips_the_headings(self):
        """A heading is not a thing that can be chosen, so the pointer never lands on one."""
        window = FakeWindow(keys=[curses.KEY_DOWN, ord(" "), 10])
        ui._checkboxes(window, " Custom ", self.GROUPS, {})
        lines = window.text().splitlines()
        chosen = [line for line in lines if line.strip().startswith(("▸", ">"))]
        self.assertTrue(chosen, lines)
        self.assertIn("[", chosen[0],
                      f"the cursor landed on a heading: {chosen[0]}")

    def test_only_iarch_session_choices_are_shown(self):
        self.assertEqual(["sessions"], [key for key, _, _ in self.GROUPS])

    def test_a_prefilled_set_is_drawn_as_ticked(self):
        window = FakeWindow(keys=[10])
        ui._checkboxes(window, " Sessions ", self.GROUPS, {"sessions": {"classic", "legacy"}})
        self.assertIn("[x] Classic", window.text())
        self.assertIn("[x] Legacy", window.text())

    def test_q_leaves_with_nothing(self):
        self.assertIsNone(ui._checkboxes(FakeWindow(keys=[ord("q"), 10]), " Custom ",
                                         self.GROUPS, {}))


class TheProgressBar(unittest.TestCase):
    def bar_for(self, step, total, unicode_ok):
        window = FakeWindow(keys=[ord("l"), ord("l")])
        with patch.object(ui, "has_unicode", return_value=unicode_ok):
            ui._progress(window, step, total, "Core packages", ["one line"], collapsed=False)
        return window.text()

    def test_the_bar_is_a_bar_at_zero_half_and_full(self):
        for unicode_ok, full, empty in ((True, "█", "░"), (False, "#", "-")):
            with self.subTest(unicode=unicode_ok):
                nothing = self.bar_for(0, 10, unicode_ok)
                half = self.bar_for(5, 10, unicode_ok)
                done = self.bar_for(10, 10, unicode_ok)
                self.assertNotIn(full, nothing)
                self.assertIn(full, half)
                self.assertIn(empty, half)
                bar = next(line for line in done.splitlines() if line.lstrip().startswith("["))
                self.assertNotIn(empty, bar)
                self.assertIn("5/10", half)

    def test_an_ascii_terminal_gets_no_unicode_at_all(self):
        text = self.bar_for(5, 10, False)
        self.assertTrue(all(ord(char) < 128 for char in text), text)

    def test_the_log_is_collapsed_until_it_is_asked_for(self):
        window = FakeWindow(keys=[ord("l")])
        ui._progress(window, 3, 10, "Core packages", ["a line that was hidden"], collapsed=True)
        self.assertNotIn("a line that was hidden", window.text())
        self.assertIn("press l", window.text())
        window = FakeWindow(keys=[ord("l")])
        ui._progress(window, 3, 10, "Core packages", ["a line that was shown"], collapsed=False)
        self.assertIn("a line that was shown", window.text())


class TheWholeFlowThroughTheScreens(unittest.TestCase):
    """One key script per path, asserting the plan that comes out of the end."""

    def test_curses_initialization_error_fails_closed_with_recovery_hint(self):
        error = curses.error("terminal unavailable")
        output = StringIO()
        with patch.object(ui.curses, "wrapper", side_effect=error), redirect_stderr(output):
            plan = ui.run_curses([], {}, Path("unused-plan.json"))
        self.assertIsNone(plan)
        self.assertIn("--plain or --answers", output.getvalue())
        self.assertIn("Nothing was changed", output.getvalue())

    def run_flow(self, keys, report_name="arch-vanilla"):
        keys = list(keys)
        # Consent follows the derivative/live-media gates and precedes install choices.
        report_data = report(report_name)
        consent_at = 1 + int(ui._is_derivative(report_data)) + int(bool(report_data.get("live_media")))
        keys.insert(consent_at, 10)
        import tempfile
        directory = tempfile.mkdtemp(prefix="iarch-ui-")
        plan_path = Path(directory) / "install-plan.json"
        from tools import preflight
        rows = preflight.status_table(report(report_name))
        window = FakeWindow(keys=keys)

        class Wrapper:
            def __init__(self, win):
                self.win = win

            def __call__(self, function):
                return function(self.win)

        with patch.object(ui.curses, "wrapper", Wrapper(window)), \
                patch.object(ui, "has_unicode", return_value=False):
            plan = ui.run_curses(rows, report(report_name), plan_path)
        return plan, window, plan_path

    def test_recommended_path_reaches_the_final_start_confirmation(self):
        """Welcome -> setup -> sessions/themes -> summary -> final start confirmation."""
        plan, window, plan_path = self.run_flow([10, 10, 10, 10, 10])
        self.assertIsNotNone(plan, window.text())
        self.assertEqual("recommended", plan["preset"])
        saved = json.loads(plan_path.read_text(encoding="utf-8"))
        self.assertEqual(plan, saved)
        self.assertEqual("curses", saved["made_by"])
        self.assertIn("Read-only checks of this machine", window.text())

    def test_the_first_screen_carries_the_six_rows(self):
        plan, window, _ = self.run_flow([ord("q"), 10])
        self.assertIsNone(plan)
        text = window.text()
        for label in ("System", "Package manager", "Live session", "Graphics", "Network",
                      "Free space"):
            self.assertIn(label, text)

    def test_a_derivative_is_a_question_and_a_yes_is_recorded_in_the_plan(self):
        plan, window, _ = self.run_flow([10, 10, 10, 10, 10, 10], "endeavouros")
        self.assertIsNotNone(plan, window.text())
        self.assertTrue(plan["allow_derivative"])
        self.assertIn("Arch-based derivative", window.text())

    def test_a_derivative_can_be_refused(self):
        plan, window, _ = self.run_flow([10, curses.KEY_DOWN, 10], "manjaro")
        self.assertIsNone(plan, "Stop on the derivative screen still produced a plan")

    def test_live_media_offers_preflight_only_first(self):
        plan, window, plan_path = self.run_flow([10, 10], "arch-live")
        self.assertEqual("preflight", plan["preset"])
        self.assertEqual("preflight", json.loads(plan_path.read_text(encoding="utf-8"))["preset"],
                         "preflight-only chose to change nothing and still wrote a plan that "
                         "would change something")

    def test_live_media_can_continue_anyway(self):
        plan, window, _ = self.run_flow([10, curses.KEY_DOWN, 10, 10, 10, 10, 10], "arch-live")
        self.assertIsNotNone(plan, window.text())
        self.assertEqual("recommended", plan["preset"])

    def test_sessions_and_themes_are_recorded_in_plan(self):
        plan, window, _ = self.run_flow([10, 10, 10, 10, 10])
        self.assertIsNotNone(plan, window.text())
        self.assertEqual(["classic", "dynamic", "legacy"], plan["sessions"])
        self.assertEqual(set(ui.THEME_IDS), set(plan["themes"]))

    def test_q_at_the_summary_changes_nothing(self):
        plan, window, plan_path = self.run_flow([10, 10, 10, ord("q"), curses.KEY_DOWN, 10, ord("q"), 10])
        self.assertIsNone(plan)
        self.assertFalse(plan_path.exists(),
                         "a plan was written even though the summary was declined")

    def test_the_summary_shows_the_same_plan_that_is_written(self):
        plan, window, plan_path = self.run_flow([10, 10, 10, 10, 10])
        text = window.text()
        self.assertIn("3 sessions, 12 themes", text)
        self.assertIn("Will change:", text)
        self.assertIn("Will not change:", text)
        self.assertIn("third-party apps/repos", text)
        self.assertEqual("recommended", plan["preset"])


if __name__ == "__main__":
    unittest.main()
