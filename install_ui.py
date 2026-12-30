#!/usr/bin/env python3
# Copyright (C) 2026 Safari - GPL-3.0-or-later
"""The installer's front end: a curses wizard that collects choices and writes a plan.

What this program is allowed to do is the whole design: it **reads** the preflight
report and it **writes one plan file**. It installs nothing, asks the system for no
privilege, edits no configuration and starts no service. `install.sh` reads the plan
back and runs its own bash steps, which is what keeps every safety rule this repository
already enforces -- `lib/packages.sh`'s printed plan and `--needed`, the manifest, the
backups, the display-manager record, the confirmation whose default is no -- in exactly
one place.

It is standard library only (`curses`, `json`, `shlex`), because it runs before anything
has been installed on the machine, including the machine's own extra packages.

Five stages:

1. **Welcome and checks** -- the six-row table `tools/preflight.py --status` prints, plus
   the derivative warning and the live-medium warning as their own lines.
2. **Choose setup** -- Recommended (default), or choose sessions and themes yourself.
3. **Sessions and themes** -- select iArch session payloads and themes; Bluetooth appears
   only when the preflight report detects an adapter.
4. **Summary and confirm** -- review what the plan will do and what it will not do.
5. **Ready to install** -- explicit final handoff to `install.sh`; its numbered step output
   provides live progress and recovery guidance.

Three ways to run it, and the last two are why it is safe to call from a pipeline:

* ``install_ui.py`` -- curses when stdin and stdout are a terminal, argparse-free plain
  text otherwise;
* ``install_ui.py --answers FILE`` -- take the answers from a file (or `-` for stdin) and
  write the plan with no screen at all;
* ``install_ui.py --status`` -- print the checks and exit, which is what `install.sh
  --preflight-only` does today.

``NO_COLOR`` is honoured, every screen fits 80x24, and no screen needs a unicode glyph:
the tick, the bar and the bullets all have ASCII forms chosen by whether the terminal's
encoding can carry the pretty ones. The bar is drawn from `#` and `-` because a progress
bar that becomes mojibake on a serial console is worse than no bar.
"""
from __future__ import annotations

import argparse
import curses
import json
import os
from pathlib import Path
import shlex
import sys
import textwrap

ROOT = Path(__file__).resolve().parents[1]
PLAN_VERSION = 1
PLAN_NAME = "install-plan.json"
DEFAULT_PANEL = ["Sessions  3 available", "Themes  12 available",
                 "Time  20-45 min", "Disk  see preflight"]

#: The six rows the first screen shows, in the order a person thinks about them, mapped
#: to the finding each row is. `install.sh` prints the same words.
ROW_LABELS = ("system", "packages", "live", "graphics", "network", "space")

#: The three setup profiles. Each profile stays within iArch's session and theme
#: scope; third-party application bundles are intentionally not offered here.
PRESETS = {
    "recommended": {"label": "Recommended", "blurb": "Classic session, default theme set"},
    "minimal": {"label": "Choose sessions and themes", "blurb": "Select session engines and theme packs"},
    "custom": {"label": "Custom", "blurb": "Choose sessions and themes yourself"},
}

GROUPS = (("sessions", "Sessions", [("classic", "Classic"), ("dynamic", "Dynamic"),
                                      ("legacy", "Legacy")]),)

#: The values each group offers, by key, derived once from GROUPS -- used to refuse an
#: answers file that names a package this installer does not know.
THEME_CHOICES = (
    ("ember", "Ember - warm copper and ember glow"),
    ("gold-noir", "Gold Noir - dark surfaces with antique gold"),
    ("violet-dusk", "Violet Dusk - quiet twilight violet"),
    ("forest-mist", "Forest Mist - cool green and soft fog"),
    ("mauve-eclipse", "Mauve Eclipse - muted mauve and charcoal"),
    ("crimson-flow", "Crimson Flow - deep red with flowing highlights"),
    ("midnight-glass", "Midnight Glass - dark translucent blue"),
    ("frosted-light", "Frosted Light - bright, calm neutral"),
    ("aurora", "Aurora - saturated northern lights"),
    ("crimson-plasma", "Crimson Plasma - vivid red contrast"),
    ("tokyo-night-glass", "Tokyo Night - cool neon city palette"),
    ("mono-ice", "Mono Ice - restrained blue-grey monochrome"),
)
THEME_IDS = [value for value, _ in THEME_CHOICES]
GROUP_VALUES = {key: [value for value, _ in items] for key, _, items in GROUPS}
GROUP_VALUES["themes"] = THEME_IDS
GROUP_VALUES["sessions"] = ["classic", "dynamic", "legacy"]

#: An option whose answer decides itself. `nvidia` is the one this part removed from
#: the questionnaire: the graphics row of the report either found an NVIDIA controller
#: or it did not, and only an ambiguous machine is asked.
AUTO_ANSWERS = ("nvidia",)


class PlanError(Exception):
    """A plan that cannot be used, said as a sentence rather than a traceback."""


# --- the plan ---------------------------------------------------------------


DEPRECATED_PLAN_KEYS = {"browser", "gaming", "players", "optional_all", "printer",
                       "audio", "vlc_plugins", "flatpak_optional", "easyeffects",
                       "dolby", "ddcutil"}


def default_plan():
    return {"version": PLAN_VERSION, "preset": "recommended", "session": "classic",
            "sessions": ["classic"], "engine": "classic", "bluetooth": False,
            "allow_derivative": False, "allow_aur_greeter": False, "theme": "", "themes": list(THEME_IDS),
            "made_by": "defaults", "warnings": []}


def plan_from_answers(answers, report=None):
    answers = dict(answers)
    retired = DEPRECATED_PLAN_KEYS.intersection(answers)
    if retired:
        print("Note: deprecated third-party software answers were ignored.", file=sys.stderr)
        for key in retired: answers.pop(key, None)
    plan = default_plan()
    plan["made_by"] = "answers"
    preset = str(answers.get("preset", "recommended")).lower()
    if preset not in PRESETS:
        raise PlanError(f"preset: {preset!r} is not one of {', '.join(PRESETS)}")
    plan["preset"] = preset
    for key, allowed in (("session", ("classic", "dynamic", "legacy", "all")),
                         ("engine", ("classic", "dynamic"))):
        if key in answers:
            value = str(answers[key])
            if value not in allowed: raise PlanError(f"{key}: {value!r} is not one of {', '.join(allowed)}")
            plan[key] = value
    if "sessions" in answers:
        values = answers["sessions"]
        if isinstance(values, str): values = values.replace(",", " ").split()
        unknown = sorted(set(values) - {"classic", "dynamic", "legacy"})
        if unknown: raise PlanError("sessions: unknown selection " + ", ".join(unknown))
        if not values: raise PlanError("sessions: choose at least one session")
        plan["sessions"] = sorted(set(values))
        plan["session"] = plan["sessions"][0] if len(plan["sessions"]) == 1 else "all"
    if "themes" in answers:
        values = answers["themes"]
        if isinstance(values, str): values = values.replace(",", " ").split()
        unknown = sorted(set(values) - set(THEME_IDS))
        if unknown: raise PlanError("themes: unknown selection " + ", ".join(unknown))
        plan["themes"] = sorted(set(values))
    if "theme" in answers: plan["theme"] = str(answers["theme"])
    if "bluetooth" in answers and (report or {}).get("bluetooth"):
        plan["bluetooth"] = bool(answers["bluetooth"])
    if "allow_derivative" in answers: plan["allow_derivative"] = bool(answers["allow_derivative"])
    if "allow_aur_greeter" in answers:
        value = answers["allow_aur_greeter"]
        if isinstance(value, str):
            lowered = value.strip().lower()
            if lowered not in {"yes", "no", "true", "false", "1", "0"}:
                raise PlanError("allow_aur_greeter: use yes or no")
            value = lowered in {"yes", "true", "1"}
        plan["allow_aur_greeter"] = bool(value)
    if report: plan["nvidia"] = bool(report.get("nvidia"))
    return plan


def plan_warnings(plan, report=None):
    """The lines the Summary screen shows under "what this does not do"."""
    report = report or {}
    out = []
    if report.get("nvidia"):
        out.append("NVIDIA flags are written because the report found NVIDIA hardware; no driver is installed or changed.")
    return out


def write_plan(path, plan):
    """Write the plan atomically, so a killed run cannot leave half a plan behind."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return path


def read_plan(path):
    """Read a plan back, refusing one this program did not write."""
    try:
        plan = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PlanError(f"could not read {path}: {exc}") from None
    if not isinstance(plan, dict) or plan.get("version") != PLAN_VERSION:
        raise PlanError(f"{path} is not a plan this installer wrote (no version "
                        f"{PLAN_VERSION})")
    return plan


def parse_answers(text):
    """Parse key=value or JSON answers; retire old third-party app selections."""
    stripped = text.strip()
    if not stripped: return {}
    if stripped.startswith("{"):
        try: answers = json.loads(stripped)
        except ValueError as exc: raise PlanError(f"the answers file is JSON but could not be read: {exc}") from None
    else:
        answers = {}
        for number, line in enumerate(stripped.splitlines(), 1):
            line = line.split("#", 1)[0].strip()
            if not line: continue
            key, sep, value = line.partition("=")
            if not sep: raise PlanError(f"answers line {number} is not key=value: {line!r}")
            key, value = key.strip(), value.strip()
            if value.lower() in ("yes", "true", "on", "1"): answers[key] = True
            elif value.lower() in ("no", "false", "off", "0"): answers[key] = False
            elif key in ("sessions", "themes"): answers[key] = shlex.split(value) if value else []
            else: answers[key] = value
    if not isinstance(answers, dict): raise PlanError("answers JSON must contain an object")
    retired = DEPRECATED_PLAN_KEYS.intersection(answers)
    if retired:
        print("Note: deprecated third-party software answers were ignored.", file=sys.stderr)
        for key in retired: answers.pop(key, None)
    return answers


# --- presentation that does not need curses ---------------------------------


def has_unicode(stream=None):
    """Can this terminal carry a tick and a block? A serial console cannot."""
    stream = stream or sys.stdout
    encoding = (getattr(stream, "encoding", None) or "").lower()
    return "utf" in encoding


def glyphs(unicode_ok):
    return {
        "ok": "✓" if unicode_ok else "OK",
        "warn": "!" if unicode_ok else "!",
        "problem": "✗" if unicode_ok else "X",
        "bar_full": "█" if unicode_ok else "#",
        "bar_empty": "░" if unicode_ok else "-",
        "bullet": "•" if unicode_ok else "-",
        "arrow": "→" if unicode_ok else "->",
    }


STATE_WORDS = {"OK": "ok", "WARNING": "warning", "PROBLEM": "problem"}

#: The narrowest terminal this wizard draws on, and the width every text screen wraps to.
#: 76 rather than 80 so a line never sits in the last column, where a terminal that
#: autowraps writes one character and scrolls the whole screen.
SCREEN_WIDTH = 76


def wrap(line, width=SCREEN_WIDTH, indent="     "):
    """One long sentence as several lines, continuation indented under its bullet.

    The screens are drawn on a terminal whose size this program does not control, and a
    curses window silently truncates. Wrapping here means the summary survives 80x24 and
    the same text is readable when it is printed into a log.
    """
    import textwrap
    return textwrap.wrap(line, width=width, subsequent_indent=indent,
                         break_long_words=False, break_on_hyphens=False) or [""]


def colours(stream=None):
    """(ok, warning, problem, reset) or four empty strings.

    `NO_COLOR` wins over everything, per the standard, and a stream that is not a
    terminal gets no escape bytes at all -- a plan printed into a log file should be the
    plan, not the plan and thirty-seven `\x1b`s.
    """
    stream = stream or sys.stdout
    if os.environ.get("NO_COLOR") or not getattr(stream, "isatty", lambda: False)():
        return "", "", "", ""
    return "", "", "", ""


def status_lines(rows, unicode_ok=True):
    """The first screen as lines of text, which is also what `--status` prints.

    Fixed width on purpose: the label is 16 columns and the state 8, so the details line
    up in a column on every terminal rather than only on the one they were written on.
    """
    mark = glyphs(unicode_ok)
    ok, warn, problem, reset = colours()
    marks = {"OK": (mark["ok"], ok), "WARNING": (mark["warn"], warn),
             "PROBLEM": (mark["problem"], problem)}
    lines = []
    for label, state, detail in rows:
        symbol, colour = marks.get(state, ("?", ""))
        lines.append(f"  {colour}{symbol}{reset} {label:<16} "
                     f"{STATE_WORDS.get(state, state):<8} {detail}")
    return lines


def summary_lines(plan, report=None, unicode_ok=True, expanded=False):
    """Compact two-column review; the potentially long theme catalogue is opt-in."""
    sessions = plan.get("sessions") or [plan.get("session", "classic")]
    themes = plan.get("themes") or []
    free = (report or {}).get("root_free_bytes")
    space = f"{free / (1024 ** 3):.1f} GiB free" if isinstance(free, int) else "see preflight report"
    lines = [f"  {len(sessions)} sessions, {len(themes)} themes",
             f"  {'Sessions':<14}{', '.join(sessions)}",
             f"  {'Themes':<14}{len(themes)} selected" + (" (T expands)" if not expanded else ""),
             f"  {'Estimate':<14}20-45 minutes",
             f"  {'Disk space':<14}{space}",
             f"  {'Bluetooth':<14}{'enabled' if plan.get('bluetooth') else 'unchanged'}",
             f"  {'NVIDIA':<14}{'hardware flags only' if plan.get('nvidia') else 'unchanged'}"]
    if expanded:
        lines += ["", "  Selected themes:"]
        lines.extend(f"    {theme}" for theme in themes)
    lines += ["", "  Will change: selected iArch sessions/themes and managed files with backups",
              "  Will not change: unrelated files, third-party apps/repos, or packages"]
    for warning in plan_warnings(plan, report):
        lines += wrap(f"    Note: {warning}")
    return lines


def done_lines(manifest_path, state_path, plan, backups=(), unicode_ok=True):
    """The Done screen: what happened, where the paperwork is, what to do next."""
    mark = glyphs(unicode_ok)
    lines = [f"  {mark['ok']} the install finished.", ""]
    if plan is not None:
        lines.append(f"  Preset: {PRESETS[plan['preset']]['label']}")
    lines += [f"  Files created   {manifest_path}",
              f"  State           {state_path}"]
    if backups:
        lines.append("  Backups         (the files this install replaced)")
        lines += [f"                  {path}" for path in list(backups)[:5]]
    else:
        lines.append("  Backups         none: nothing the installer replaced was new to it")
    lines += ["", "  Next steps:",
              "   1. At the login screen choose the iArch Hyprland session.",
              "   2. Switch session from the login screen; change themes with iarch-theme apply <id>.",
              "   3. Backups are timestamped beside the files this install replaced.",
              "   4. Undo with ./uninstall.sh; it reads the manifest and restores backups.",
              "   5. Check the machine any time with scripts/iarch-check.sh",
              "", "  If something is wrong:"]
    for line in (f"{manifest_path} lists every file this run created;",
                 "the .bak files beside them are what was there before, and",
                 "./uninstall.sh reads the manifest back to remove only those files."):
        lines += wrap(f"   {line}")
    return lines


# --- the curses screens -----------------------------------------------------


import re


class Cell:
    """One terminal cell: printable character plus a semantic style name."""
    __slots__ = ("char", "style")

    def __init__(self, char=" ", style="body"):
        self.char = char
        self.style = style


def _resize_window(stdscr):
    """Synchronize curses dimensions with the PTY before the next full frame."""
    try:
        size = os.get_terminal_size(sys.stdin.fileno())
        cols, rows = size.columns, size.lines
        if stdscr.getmaxyx() != (rows, cols):
            curses.resizeterm(rows, cols)
            try: stdscr.resize(rows, cols)
            except curses.error: pass
        stdscr.clearok(True)
    except (AttributeError, OSError, curses.error):
        try: stdscr.clearok(True)
        except (AttributeError, curses.error): pass


def _page(title):
    """Map a view label to its stable wizard step and display name."""
    value = title.strip().lower()
    if "welcome" in value or "check" in value:
        return 1, "Welcome"
    if "setup" in value or "experience" in value or "derivative" in value or "live" in value:
        return 2, "Choose setup"
    if "session" in value or "theme" in value:
        return 3, "Sessions and themes"
    if "summary" in value:
        return 4, "Summary"
    if "done" in value:
        return 5, "Done"
    if "ready" in value:
        return 5, "Ready"
    if "progress" in value or "install" in value:
        return 5, "Progress"
    return 1, "Welcome"


def _wrap_lines(lines, width):
    output = []
    for raw in lines:
        text = str(raw)
        if not text:
            output.append("")
            continue
        indent = re.match(r"^\s*", text).group(0)
        output.extend(textwrap.wrap(text, width=max(1, width), initial_indent="",
                                    subsequent_indent=indent,
                                    break_long_words=False, break_on_hyphens=False) or [""])
    return output


def render(state, rows, cols):
    """Pure layout function: return rows of styled cells, with no curses side effects."""
    blank = [[Cell() for _ in range(max(0, cols))] for _ in range(max(0, rows))]
    if rows <= 0 or cols <= 0:
        return blank
    if rows < 20 or cols < 60:
        msg = "Please enlarge the window to at least 60 columns by 20 rows."
        y = rows // 2
        for x, char in enumerate(msg[:max(0, cols - 2)], 1):
            blank[y][x] = Cell(char, "warning")
        return blank

    wide = bool(state.get("unicode", True))
    frame = ("┌", "─", "┐", "│", "└", "┘") if wide else ("+", "-", "+", "|", "+", "+")
    card_width = min(cols - 4, 100)
    left = (cols - card_width) // 2
    top = 1
    bottom = rows - 2
    inner = card_width - 2
    panel = state.get("panel") if cols >= 100 else None
    panel_width = min(28, max(0, inner // 3)) if panel else 0
    content_width = inner - (panel_width + 3 if panel_width else 0)
    content_x = left + 1
    panel_x = content_x + content_width + 2

    def put(y, x, text, style="body", limit=None):
        if not (0 <= y < rows): return
        for i, char in enumerate(text[:limit if limit is not None else cols]):
            xx = x + i
            if 0 <= xx < cols:
                blank[y][xx] = Cell(char, style)

    def border(y, left_char, middle, right_char):
        put(y, left, left_char + middle * (card_width - 2) + right_char, "border", card_width)

    border(top, frame[0], frame[1], frame[2])
    border(bottom, frame[4], frame[1], frame[5])
    step, page = state.get("step", _page(state.get("title", "")))
    title_left = "iArch by Safari"
    title_right = f"Step {step} of 5 - {page}"
    available = inner - len(title_left) - 1
    title_right = title_right[:max(0, available)]
    header = title_left.ljust(max(len(title_left), inner - len(title_right))) + title_right
    put(top + 1, content_x, header, "title", inner)
    dots = " ".join("●" if n == step else ("○" if wide else "o") for n in range(1, 6))
    if not wide: dots = " ".join("*" if n == step else "o" for n in range(1, 6))
    put(top + 2, content_x, dots, "progress", content_width)
    put(top + 3, left, frame[3] + frame[1] * inner + frame[3], "border", card_width)
    footer_y = bottom - 2
    divider_y = footer_y - 1
    put(divider_y, left, frame[3] + frame[1] * inner + frame[3], "border", card_width)
    put(footer_y, content_x, state.get("footer", ""), "hint", inner)

    if panel_width:
        for y in range(top + 3, bottom):
            put(y, panel_x - 1, frame[3], "border", 1)
        panel_lines = ["What you get", *state.get("panel", [])]
        panel_y = top + 4
        for i, text in enumerate(panel_lines):
            wrapped_lines = _wrap_lines([text], panel_width - 2)
            for wrapped in wrapped_lines:
                if panel_y < divider_y:
                    put(panel_y, panel_x, wrapped, "panel-title" if i == 0 else "panel", panel_width - 2)
                panel_y += 1

    available_rows = max(0, divider_y - (top + 4))
    content = _wrap_lines(state.get("lines", []), content_width)
    cursor = max(0, int(state.get("cursor", 0)))
    window_rows = available_rows
    has_more = len(content) > window_rows
    top_marker = has_more and cursor >= window_rows - 1
    bottom_marker = has_more
    item_rows = max(1, window_rows - int(top_marker) - int(bottom_marker))
    start = max(0, cursor - item_rows + 1)
    end = min(len(content), start + item_rows)
    top_marker = start > 0
    bottom_marker = end < len(content)
    visible = (["... more above ..."] if top_marker else []) + content[start:end]
    if bottom_marker:
        visible.append("... more below ...")
    for i, line in enumerate(visible):
        style = "selected" if line.lstrip().startswith((">", "▸", "*", "[x]")) else "body"
        lower = line.lower()
        if any(word in lower for word in ("error", "problem", "failed")):
            style = "error"
        elif any(word in lower for word in ("warning", "note:")):
            style = "warning"
        elif any(word in lower for word in (" ok ", "✓", "passed")):
            style = "status"
        put(top + 4 + i, content_x, line, style, content_width)
    return blank


def _screen(stdscr, marks, title, lines, footer, cursor=0, panel=None, resized=False):
    """One curses drawing path for all pages; the pure renderer owns every cell."""
    height, width = stdscr.getmaxyx()
    try:
        unicode_ok = has_unicode()
    except (UnicodeError, TypeError):
        unicode_ok = False
    if panel is None and width >= 100:
        panel = DEFAULT_PANEL
    state = {"title": title, "lines": lines, "footer": footer, "cursor": cursor,
             "unicode": unicode_ok, "panel": panel}
    grid = render(state, height, width)
    try:
        stdscr.erase()
        stdscr.touchwin()
    except (AttributeError, curses.error):
        pass
    try:
        stdscr.clearok(True)
    except (AttributeError, curses.error):
        pass
    try:
        color = not os.environ.get("NO_COLOR") and curses.has_colors()
    except curses.error:
        color = False
    pairs = {}
    if color:
        try:
            if not curses.has_colors(): raise curses.error
            curses.start_color()
            curses.use_default_colors()
            limit = 256 if getattr(curses, "COLORS", 0) >= 256 else 8
            curses.init_pair(1, 39 if limit == 256 else curses.COLOR_CYAN, -1)
            curses.init_pair(2, curses.COLOR_GREEN, -1)
            curses.init_pair(3, curses.COLOR_YELLOW, -1)
            curses.init_pair(4, curses.COLOR_RED, -1)
            pairs = {"title": curses.color_pair(1) | curses.A_BOLD,
                     "progress": curses.color_pair(1), "status": curses.color_pair(2),
                     "warning": curses.color_pair(3), "error": curses.color_pair(4)}
        except curses.error:
            color = False
    dim = getattr(curses, "A_DIM", 0)
    style_attrs = {"border": curses.A_NORMAL, "title": pairs.get("title", curses.A_BOLD),
                   "progress": pairs.get("progress", curses.A_BOLD),
                   "panel-title": curses.A_BOLD, "panel": curses.A_DIM if hasattr(curses, "A_DIM") else 0,
                   "hint": dim, "body": curses.A_NORMAL,
                   "selected": curses.A_REVERSE | curses.A_BOLD,
                   "status": pairs.get("status", curses.A_BOLD),
                   "warning": pairs.get("warning", curses.A_BOLD),
                   "error": pairs.get("error", curses.A_BOLD)}
    for y, row in enumerate(grid):
        if hasattr(stdscr, "addch"):
            for x, cell in enumerate(row):
                try:
                    stdscr.addch(y, x, cell.char, style_attrs.get(cell.style, 0))
                except curses.error:
                    pass
        else:
            x = 0
            while x < len(row):
                style = row[x].style
                end = x + 1
                while end < len(row) and row[end].style == style:
                    end += 1
                text = "".join(cell.char for cell in row[x:end])
                try:
                    stdscr.addnstr(y, x, text, len(text), style_attrs.get(style, 0))
                except curses.error:
                    pass
                x = end
    stdscr.refresh()


def _help_screen(stdscr, title=" Wizard help "):
    """Explain controls and recovery without writing terminal escape sequences."""
    _screen(stdscr, None, title, [
        "  Move with Up/Down or j/k; Enter selects the highlighted row.",
        "  Press ? for this help, q or Esc to ask before leaving.",
        "  Resize the terminal to redraw; enlarge it if the minimum-size notice appears.",
        "  No changes are made until the installer starts after plan confirmation.",
        "  If installation stops, keep the displayed log and run ./install.sh --resume.",
    ], "Any key returns")
    stdscr.getch()


def _confirm_quit(stdscr):
    """Require an explicit second action before abandoning the wizard."""
    result = _choose(stdscr, " Leave the wizard? ",
                     [("Leave", "discard the unsaved plan"),
                      ("Keep going", "return to this screen")],
                     footer="up/down choose   Enter confirm   q return",
                     confirm_quit=False)
    return result == 0


def _choose(stdscr, title, options, blurb=None, footer=None, confirm_quit=True, expandable=False, panel=None):
    """A single-choice list: arrows or j/k, Enter to take it, q to go back a screen.

    Returns the chosen index, or None when the person pressed q. `curses.KEY_ENTER` and
    a carriage return are both accepted because a terminal that reports one and not the
    other is the same terminal that makes people think a prompt is broken.
    """
    index = 0
    expanded = False
    while True:
        current_blurb = blurb(expanded) if callable(blurb) else (blurb or [])
        lines = list(current_blurb) + [""]
        for position, (label, detail) in enumerate(options):
            pointer = ("▸" if has_unicode() else ">") if position == index else " "
            line = f" {pointer} {label}"
            if detail:
                line += f"    {detail}"
            lines.append(line)
        _screen(stdscr, None, title, lines,
                footer or "up/down choose   Enter take it   q back",
                cursor=len(current_blurb) + 1 + index,
                panel=panel(expanded) if callable(panel) else panel)
        key = stdscr.getch()
        if key == getattr(curses, "KEY_RESIZE", -999):
            _resize_window(stdscr)
            continue
        if key in (curses.KEY_UP, ord("k")):
            index = (index - 1) % len(options)
        elif key in (curses.KEY_DOWN, ord("j")):
            index = (index + 1) % len(options)
        elif key in (10, 13, curses.KEY_ENTER, ord(" ")):
            return index
        elif key == ord("?"):
            _help_screen(stdscr)
        elif expandable and key in (ord("t"), ord("T")):
            expanded = not expanded
        elif key in (ord("q"), 27):
            if not confirm_quit:
                return None
            if _confirm_quit(stdscr):
                return None


def _checkboxes(stdscr, title, groups, chosen, footer=None):
    """The Custom screen: one flat list of checkboxes, space toggles, a to move, Enter done.

    The list is flat rather than nested because a 80x24 terminal has room for about
    twenty rows and this installer's whole option set is twenty-nine; nesting would need
    a second scroll region and a second set of keys for no gain. Headings are drawn as
    non-selectable rows, which is why the cursor skips them.
    """
    rows = []
    for key, heading, items in groups:
        rows.append(("heading", heading, key, None))
        for value, label in items:
            rows.append(("item", label, key, value))
    selectable = [position for position, row in enumerate(rows) if row[0] == "item"]
    cursor = 0
    while True:
        lines = []
        selected_line = 0
        for position, (kind, label, key, value) in enumerate(rows):
            absolute = position
            if kind == "heading":
                lines.append("")
                lines.append(f"  {label}")
                continue
            pointer = ("▸" if has_unicode() else ">") if absolute == selectable[cursor] else " "
            box = "[x]" if value in chosen.get(key, ()) else "[ ]"
            if absolute == selectable[cursor]: selected_line = len(lines)
            lines.append(f" {pointer} {box} {label}")
        _screen(stdscr, None, title, lines,
                footer or "space toggle   up/down move   Enter finish   q back",
                cursor=selected_line)
        key_code = stdscr.getch()
        if key_code == getattr(curses, "KEY_RESIZE", -999):
            _resize_window(stdscr)
            continue
        if key_code in (curses.KEY_UP, ord("k")):
            cursor = (cursor - 1) % len(selectable)
        elif key_code in (curses.KEY_DOWN, ord("j")):
            cursor = (cursor + 1) % len(selectable)
        elif key_code == ord(" "):
            position = selectable[cursor]
            _, _, group_key, value = rows[position]
            current = chosen.setdefault(group_key, set())
            if value in current:
                current.discard(value)
            else:
                current.add(value)
        elif key_code in (10, 13, curses.KEY_ENTER):
            return chosen
        elif key_code == ord("?"):
            _help_screen(stdscr)
        elif key_code in (ord("q"), 27):
            if _confirm_quit(stdscr):
                return None


def _done_screen(stdscr, manifest_path, state_path, plan, backups=()):
    """Paged Done view; the recovery and undo instructions remain reachable on 24 rows."""
    lines = done_lines(manifest_path, state_path, plan, backups, has_unicode())
    offset = 0
    while True:
        _screen(stdscr, None, " Done ", lines,
                "Up/Down scroll   Enter finish", cursor=offset)
        key = stdscr.getch()
        if key in (curses.KEY_DOWN, ord("j")):
            offset = min(len(lines) - 1, offset + 1)
        elif key in (curses.KEY_UP, ord("k")):
            offset = max(0, offset - 1)
        elif key in (10, 13, curses.KEY_ENTER, ord("q")):
            return


def _progress(stdscr, step, total, label, log, collapsed=True):
    """The progress screen: the step, the bar, and the log under one key."""
    height, width = stdscr.getmaxyx()
    mark = glyphs(has_unicode())
    width_bar = max(10, min(60, width - 12))
    filled = 0 if not total else int(width_bar * step / total)
    bar = mark["bar_full"] * filled + mark["bar_empty"] * (width_bar - filled)
    lines = ["", f"  [{bar}] {step}/{total}", f"  {label}", ""]
    if not collapsed:
        lines.append("  log (l collapses):")
        lines += [f"   {line}" for line in log[-(height - 9):]]
    else:
        lines.append("  log is hidden; press l to show it")
    _screen(stdscr, mark, " Installing ", lines, "l log   q stop after this step")
    return stdscr.getch() == ord("l")


def run_curses(rows, report, plan_path):
    """The interactive path. Returns a plan, or None when the person quit."""
    def draw(stdscr):
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        stdscr.keypad(True)

        # 1. welcome and checks
        lines = ["  Read-only checks of this machine. Nothing has been changed.", ""]
        lines += status_lines(rows, has_unicode())
        lines += ["", "  Press Enter to choose what to install, q to stop here."]
        while True:
            _screen(stdscr, None, " Welcome and checks ", lines, "Enter continue   q stop")
            key = stdscr.getch()
            if key == getattr(curses, "KEY_RESIZE", -999):
                _resize_window(stdscr)
                continue
            if key == ord("?"):
                _help_screen(stdscr)
                continue
            if key in (ord("q"), 27):
                if _confirm_quit(stdscr):
                    return None
                continue
            if key in (10, 13, curses.KEY_ENTER):
                break

        # 2. the derivative warning, when this machine is one, is a decision and not a line
        allow_derivative = False
        if _is_derivative(report):
            choice = _choose(stdscr, " This is an Arch-based derivative ",
                             [("Continue", "packages come from the Arch repositories"),
                              ("Stop", "nothing will be changed")],
                             blurb=["  " + line for line in _derivative_blurb(report)])
            if choice != 0:
                return None
            allow_derivative = True

        # 2b. live media is a warning with three answers, one of which is preflight only
        if report.get("live_media"):
            choice = _choose(stdscr, " This is a live session ",
                             [("Preflight only", "print the report and stop"),
                              ("Continue anyway", "changes are lost at reboot"),
                              ("Cancel", "nothing will be changed")],
                             blurb=["  " + line for line in _live_blurb(report)])
            if choice is None or choice == 2:
                return None
            if choice == 0:
                write_plan(plan_path, dict(default_plan(), preset="preflight", made_by="curses"))
                return {"preset": "preflight"}

        # Ask source consent before any installation changes and preserve it in the plan.
        greeter_choice = _choose(stdscr, " Optional login screen package ",
            [("Yes", "noctalia-greeter-git from the Arch User Repository (AUR)"),
             ("No", "skip the login screen; Hyprland remains available from TTY")],
            blurb=["  The login screen needs one package from the AUR.",
                   "  Package: noctalia-greeter-git", "  Source: Arch User Repository (AUR)"])
        if greeter_choice is None: return None
        allow_aur_greeter = greeter_choice == 0

        # 2c. the preset
        options = [("Recommended (default)", "Classic session, required packages, all themes"),
                   ("Choose sessions and themes", "Select session payloads and theme packs")]
        chosen = _choose(stdscr, " Choose your setup ", options)
        if chosen is None:
            return None
        preset = "recommended" if chosen == 0 else "custom"
        plan = default_plan()
        plan["preset"] = preset
        plan["made_by"] = "curses"
        plan["allow_derivative"] = allow_derivative
        plan["allow_aur_greeter"] = allow_aur_greeter
        plan["nvidia"] = bool(report.get("nvidia"))
        plan["nvidia"] = bool(report.get("nvidia"))
        plan["bluetooth"] = False

        # Step 3: sessions and theme packs, all selected by default.
        session_group = (("sessions", "SESSIONS", [("classic", "Classic - dependable Hyprland session"),
                           ("dynamic", "Dynamic - fluid shell and live surfaces"),
                           ("legacy", "Legacy - compatibility session")]),)
        theme_group = (("themes", "THEMES - choose the mood", list(THEME_CHOICES)),)
        setup_groups = session_group + theme_group
        selected_setup = {"sessions": {"classic", "dynamic", "legacy"}, "themes": set(THEME_IDS)}
        if report.get("bluetooth"):
            setup_groups += (("bluetooth", "HARDWARE DETECTED", [("bluetooth", "Bluetooth support")]),)
            selected_setup["bluetooth"] = set()
        result = _checkboxes(stdscr, " Sessions and themes ", setup_groups, selected_setup)
        if result is None: return None
        plan["sessions"] = sorted(result.get("sessions", ())) or ["classic"]
        plan["session"] = plan["sessions"][0] if len(plan["sessions"]) == 1 else "all"
        plan["themes"] = sorted(result.get("themes", ()))
        plan["bluetooth"] = "bluetooth" in result.get("bluetooth", set())

        # 5. summary and confirm
        if _choose(stdscr, " Summary and confirm ",
                   [("Review plan", "continue to the final start screen"),
                    ("Cancel", "nothing will be changed")],
                   blurb=lambda expanded: summary_lines(plan, report, has_unicode(), expanded),
                   footer="Enter review   T themes   q back", expandable=True) != 0:
            return None

        if _choose(stdscr, " Ready to install ",
                   [("Start installation", "return this plan to install.sh"),
                    ("Cancel", "discard the unsaved plan")],
                   blurb=["  Your choices are ready. No system changes have happened yet.",
                          "  After this screen, install.sh runs its numbered steps and logs.",
                          "  If a step stops, use the displayed recovery guidance or --resume."]
                   ) != 0:
            return None
        write_plan(plan_path, plan)
        return plan

    try:
        return curses.wrapper(draw)
    except KeyboardInterrupt:
        return None
    except curses.error as exc:
        print(f"install_ui: terminal drawing failed ({exc}); rerun with --plain or --answers. "
              "Nothing was changed.", file=sys.stderr)
        return None


def _is_derivative(report):
    return bool(report.get("arch_based")) and not report.get("official_arch") \
        and not report.get("blackarch")


def _derivative_blurb(report):
    return [f"{report.get('os', 'this system')} is Arch-based, not vanilla Arch Linux.",
            "Packages come from the Arch repositories and the AUR, so the installer can",
            "run here: the package names are the same ones it asks for.",
            "",
            "What is unverified: service names, the greeter this distribution replaced,",
            "and the mirrorlist. The installer writes nothing to your repositories."]


def _live_blurb(report):
    reasons = "; ".join(report.get("live_reasons") or []) or "live media detected"
    return [f"Detected: {reasons}.",
            "Everything installed now is lost at reboot: the root filesystem is in RAM.",
            "Packages are unpacked into memory, so a large install can fail on space.",
            "A Wayland session may not start while an X11 desktop is running."]


# --- the plain-text path ----------------------------------------------------


def run_text(rows, report, plan_path, answers=None):
    """No curses: print the checks and the summary, write the plan, say where it is.

    This is the path `--yes` and a pipe take. It asks nothing, which is the point: a run
    with no terminal cannot be asked a question, and a run whose answers were given in a
    file has already been asked.
    """
    plan = plan_from_answers(answers or {}, report)
    write_plan(plan_path, plan)
    out = ["", "  Checks before anything changes (read-only):", ""]
    out += status_lines(rows, has_unicode())
    out += ["", "  " + "=" * 60, ""]
    out += summary_lines(plan, report, has_unicode())
    out += ["", f"  Plan written to {plan_path}", ""]
    print("\n".join(out))
    return plan


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Collect the installer's choices and write a plan. Changes nothing.")
    parser.add_argument("--plan", default="", help=f"where to write {PLAN_NAME}")
    parser.add_argument("--report", default="", help="a tools/preflight.py --json report")
    parser.add_argument("--answers", default="", metavar="FILE",
                        help="answers from a file, or - for stdin; no screen is shown")
    parser.add_argument("--status", action="store_true",
                        help="print the six-row check table and exit")
    parser.add_argument("--json", action="store_true", help="with --status: JSON")
    parser.add_argument("--allow-derivative", action="store_true",
                        help="do not ask about an Arch-based derivative")
    parser.add_argument("--preflight-only", action="store_true",
                        help="with live media: write a plan that says to change nothing")
    parser.add_argument("--print-plan", action="store_true",
                        help="print the plan instead of only writing it")
    args = parser.parse_args(argv)

    sys.path.insert(0, str(ROOT))
    from tools import preflight  # noqa: WPS433  (the sibling tool, not a dependency)

    if args.report:
        try:
            report = json.loads(Path(args.report).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"install_ui: could not read {args.report}: {exc}", file=sys.stderr)
            return 2
    else:
        report = preflight.collect()
    rows = preflight.status_table(report)
    plan_path = Path(args.plan) if args.plan else ROOT / PLAN_NAME

    if args.status:
        if args.json:
            print(json.dumps({"status": [{"row": label, "state": state, "detail": detail}
                                         for label, state, detail in rows]}, indent=2))
        else:
            print("Checks before anything changes (read-only)")
            print("\n".join(status_lines(rows, has_unicode())))
        return 1 if any(state == "PROBLEM" for _, state, _ in rows) else 0

    if any(state == "PROBLEM" for _, state, _ in rows) and not args.answers:
        print("install_ui: this machine cannot run the installer:", file=sys.stderr)
        print("\n".join(status_lines(rows, has_unicode())), file=sys.stderr)
        print("  Fix the problem rows above, or run ./install.sh --preflight-only for the "
              "detail.", file=sys.stderr)
        return 1

    try:
        interactive = sys.stdin.isatty() and sys.stdout.isatty() and not args.answers
        if args.answers:
            text = sys.stdin.read() if args.answers == "-" else \
                Path(args.answers).read_text(encoding="utf-8")
            plan = run_text(rows, report, plan_path, parse_answers(text))
        elif interactive:
            plan = run_curses(rows, report, plan_path)
            if plan is None:
                print("install_ui: stopped, and nothing was changed.", file=sys.stderr)
                return 130
        else:
            plan = run_text(rows, report, plan_path, {})
        if args.print_plan:
            print(json.dumps(plan, indent=2, sort_keys=True))
        return 0
    except PlanError as exc:
        print(f"install_ui: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
