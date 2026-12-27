#!/usr/bin/env python3
"""Static acceptance audit for Installer 3 retired menus and safety gates.

Behavioral guarantees are exercised by unittest; this audit guards the source-level
contracts that are easy to accidentally reintroduce in any installer frontend.
"""
from __future__ import annotations

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
errors: list[str] = []


def require(condition: bool, message: str) -> None:
    if not condition:
        errors.append(message)


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


installer = read("install.sh")
fedora = read("lib/installer-modes/fedora.sh")
legacy = read("lib/installer-modes/legacy-v4.sh")
ui = read("install_ui.py")
overrides = read("lib/installer-modes/plan_overrides.py")
cli_tests = read("tests/test_installer_cli.py")
mode_tests = read("tests/test_installer_modes.py")
ui_tests = read("tests/test_install_ui_curses.py")

# Old option names may remain only in compatibility parsing, ignored-key sets,
# explanatory prose, or tests. Executable menu/prompt/install handlers are forbidden.
for path in ("install.sh", "lib/installer-modes/fedora.sh", "lib/installer-modes/legacy-v4.sh", "install_ui.py", "lib/packages.sh"):
    text = read(path)
    forbidden = re.compile(r"(?im)^\s*(?:prompt|ask|install)_[a-z0-9_]*(?:browser|gaming|printer|audio|player|optional|dolby|effects)[a-z0-9_]*\s*\(\s*\)")
    require(not forbidden.search(text), f"retired third-party handler remains in {path}")
for path in ("install.sh", "lib/installer-modes/fedora.sh", "lib/installer-modes/legacy-v4.sh"):
    text = read(path)
    require(not re.search(r"(?im)^\s*(?:read_answer|read_choice)\s+.*(?:browser|gaming|printer|media player|audio effects)", text),
            f"retired menu/prompt remains in {path}")
require("DEPRECATED_PLAN_KEYS" in ui and '"gaming"' in ui, "wizard does not retain deprecated answer-key compatibility")
require('deprecated = {"browser", "gaming"' in installer, "installer plan parser no longer ignores retired keys")
require('deprecated = {"browser", "gaming"' in overrides, "plan override parser no longer ignores retired keys")
for label, source in (("Arch", installer), ("Fedora", fedora), ("legacy", legacy)):
    require("--browser" in source and "--gaming" in source and "--printer" in source,
            f"{label} CLI compatibility flags missing")
    require("deprecated" in source.lower() or "ignored" in source.lower(),
            f"{label} does not document the ignored deprecated options")
require("deprecated third-party software answers were ignored" in ui,
        "answers mode lacks its one-line compatibility notice")
require("deprecated third-party software plan choices were ignored" in installer,
        "installer plan mode lacks its one-line compatibility notice")
require("test_retired_apps_argument_is_accepted_but_ignored" in cli_tests,
        "legacy CLI deprecated-argument behavior test missing")
require("test_retired_flags_are_one_line_notices_in_plain_yes_legacy_and_all_modes" in mode_tests,
        "guided/plain/yes/legacy/all compatibility test missing")
require("test_single_file_builder_embeds_repo_and_matches_help_and_hash" in mode_tests and
        "deprecated and ignored" in mode_tests,
        "single-file builder deprecated-option behavior test missing")

# Bluetooth may be serialized only when hardware is present, and the UI labels
# make the hardware gate explicit. The implementation test also verifies this.
require('if "bluetooth" in answers and (report or {}).get("bluetooth")' in ui,
        "answers can enable Bluetooth without detected hardware")
require("bluetooth" in ui and "report" in ui and "detected" in ui.lower(),
        "wizard lacks hardware-detected Bluetooth behavior")
require("bluetooth" in read("tests/test_install_ui.py") and
        "bluetooth_hardware_present" in read("tests/test_installer_wizard.py"),
        "Bluetooth detection behavior test missing")

# Source approval and refusal-before-mutation gates.
require("confirm_required_third_party_source" in installer,
        "Arch required-source approval gate missing")
require('if [ ! -t 0 ]' in installer and "legacy third-party source declined" in installer,
        "Arch source gate does not fail safely without a terminal or on decline")
require('if [ "$SESSION_MODE" = legacy ] || [ "$SESSION_MODE" = all ]' in installer,
        "required legacy source gate does not cover legacy and all modes")
require("--yes does not approve it" in installer,
        "--yes source-approval warning missing")
require("--approve-source" in legacy and "explicit --approve-source" in legacy,
        "legacy standalone source approval is not explicit/noninteractive-safe")
require("test_yes_alone_does_not_approve_a_third_party_source" in cli_tests,
        "legacy noninteractive refusal test missing")

# Grid-backed curses contract tests must remain in the suite.
required_ui_tests = (
    "test_ascii_unicode_and_no_color_golden_grids",
    "test_centered_card_fits_80x24_and_100x30_with_ascii_and_unicode",
    "test_narrow_terminal_shows_minimum_size_notice_without_out_of_bounds_writes",
    "test_resize_event_redraws_without_selecting_an_option",
    "test_rendered_screen_strings_never_contain_terminal_escape_sequences",
    "test_arrows_and_j_and_k_move_the_selection_and_wrap",
    "test_q_and_escape_require_confirmation_before_leaving",
    "test_question_mark_opens_help_then_returns_to_the_choice",
)
for test in required_ui_tests:
    require(test in ui_tests, f"required fake-curses test missing: {test}")

if errors:
    print("Installer 3 audit FAILED:", file=sys.stderr)
    for error in errors:
        print(f" - {error}", file=sys.stderr)
    raise SystemExit(1)
print("Installer 3 static acceptance audit passed.")
