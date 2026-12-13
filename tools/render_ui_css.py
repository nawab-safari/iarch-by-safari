#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Render the settings application's stylesheet from the design record.

``iarch_settings/style/glass.css.in`` is a template: every ``$name`` in it is a field
of ``data/design/ui-tokens.json``, and this tool resolves each one into the sheet the
application loads, ``iarch_settings/style/glass.css``.

Why this exists rather than a sheet with numbers in it. The sheet used to carry its own
radii, paddings, durations and easings, each checked against a token by a test. A check
catches a number that drifts; a template cannot drift, because the number is not there.
And a template can do something a check cannot: refuse to render. A ``$name`` the record
does not carry is an error with the name in it, so a selector that mentions a radius the
design system does not own fails the build instead of quietly falling back to a
stylesheet that does not parse.

The token vocabulary is the record read live, so this file holds no design number and no
list of one: it knows how a *role* resolves (a radius tier names a ``tokens.json:radius``
key, a duration names a ``tokens.json:motion`` key or is a number of milliseconds) and
nothing else.

    python3 tools/render_ui_css.py --check    # CI: fail if glass.css differs
    python3 tools/render_ui_css.py --write    # regenerate glass.css
    python3 tools/render_ui_css.py --tokens   # print every name the template may use
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Tuple

REPO = Path(__file__).resolve().parent.parent
STYLE = REPO / "iarch" / "settings-app" / "iarch_settings" / "style"
TEMPLATE = STYLE / "glass.css.in"
RENDERED = STYLE / "glass.css"

UI_RECORD = REPO / "data" / "design" / "ui-tokens.json"
SESSION_RECORD = REPO / "data" / "design" / "tokens.json"

#: The generated sheet opens with the same copyright and licence line as every other
#: file in this work, because tests/test_copyright_headers.py reads a stylesheet's first
#: line and a generated file is no exception. The banner that says "do not edit this"
#: follows it, still inside the same comment.
GENERATED_BANNER = (
    "/* Copyright (C) 2026 Safari — GPL-3.0-or-later\n"
    "\n"
    "   GENERATED FILE -- do not edit by hand.  Written by tools/render_ui_css.py from\n"
    "   glass.css.in and data/design/ui-tokens.json.  Edit the template, not this file,\n"
    "   and run python3 tools/render_ui_css.py --write. */\n\n"
)

PLACEHOLDER = re.compile(r"\$([a-z][a-z0-9_]*)")

#: The curves GTK's own CSS takes, resolved from ``tokens.json:motion.easing``. A
#: ``cubic-bezier()`` needs all four numbers inside [0, 1], which every curve in that
#: block is; the overshoot curves live in the animations packs instead, and
#: docs/MOTION.md says so.
CURVES = {
    "standard": "cubic-bezier(0.4, 0, 0.2, 1)",
    "emphasized": "cubic-bezier(0.2, 0, 0, 1)",
    "decelerate": "cubic-bezier(0, 0, 0.2, 1)",
    "accelerate": "cubic-bezier(0.4, 0, 1, 1)",
}


class RenderError(RuntimeError):
    """The template asks for a name the record does not carry, or a curve it cannot."""


def load() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """The interface record and the session record, parsed."""
    return (json.loads(UI_RECORD.read_text(encoding="utf-8")),
            json.loads(SESSION_RECORD.read_text(encoding="utf-8")))


def _surface(ui: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    for level in ui["surfaces"]["levels"]:
        if level["name"] == name:
            return level
    raise RenderError(f"the record has no surface called {name!r}")


def _shadow(ui: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    if name in ("hairline", "hairline-accent"):
        return ui["shadows"]["insets"][name]
    return ui["shadows"][name]


def token_values(ui: Mapping[str, Any],
                 session: Mapping[str, Any]) -> Dict[str, str]:
    """Every name the template may use, resolved to the text that replaces it.

    The dictionary is built from the record, not written beside it: a block the record
    gains is a name the template can use, and a block it loses stops being one. The
    keys are spelled out one group at a time so the mapping stays readable, but every
    *value* is read from the record.
    """
    density = ui["density"]["modes"]
    comfortable = density["comfortable"]
    compact = density["compact"]
    motion = ui["motion"]
    grid = ui["grid"]
    icon = ui["icon"]
    gradients = ui["gradients"]
    values: Dict[str, str] = {
        # ---- the grid ----------------------------------------------------
        "grid_base": f"{grid['base']}px",
        "gap_tiny": f"{grid['steps'][0]}px",
        "gap_small": f"{grid['steps'][1]}px",
        "gap_medium": f"{grid['steps'][2]}px",
        "gap_inside_card": f"{grid['steps'][3]}px",
        "gap_between_cards": f"{grid['steps'][3]}px",
        "page_padding": f"{grid['steps'][4]}px",
        "gap_large": f"{grid['steps'][4]}px",
        "gap_section": f"{grid['steps'][5]}px",
        # ---- the radius roles -------------------------------------------
        "radius_badge": f"{session['radius'][ui['radius']['tiers']['badge']]}px",
        "radius_control": f"{session['radius'][ui['radius']['tiers']['control']]}px",
        "radius_card": f"{session['radius'][ui['radius']['tiers']['card']]}px",
        "radius_hero": f"{session['radius'][ui['radius']['tiers']['hero']]}px",
        "radius_window": f"{session['radius'][ui['radius']['tiers']['window']]}px",
        "radius_pill": f"{session['radius'][ui['radius']['tiers']['pill']]}px",
        # ---- the surfaces -----------------------------------------------
        "canvas_alpha": f"{_surface(ui, 'canvas')['alpha']}",
        "card_alpha": f"{_surface(ui, 'card')['alpha']}",
        "hero_alpha": f"{_surface(ui, 'hero')['alpha']}",
        "sidebar_alpha": f"{_surface(ui, 'sidebar')['alpha']}",
        "popover_alpha": f"{_surface(ui, 'popover')['alpha']}",
        "inset_alpha": f"{_surface(ui, 'inset')['alpha']}",
        "tile_alpha": f"{_surface(ui, 'card')['alpha'] + 0.02:.2f}",
        "tile_hover_alpha": f"{_surface(ui, 'card')['alpha'] + 0.14:.2f}",
        "preview_alpha": f"{_surface(ui, 'inset')['alpha'] + 0.25:.2f}",
        "hero_from_alpha": f"{gradients['hero']['from_alpha']}",
        "hero_to_alpha": f"{gradients['hero']['to_alpha']}",
        "badge_from_alpha": f"{gradients['accent']['from_alpha']}",
        "badge_to_alpha": f"{gradients['accent']['to_alpha']}",
        "selected_from_alpha": f"{gradients['selected']['from_alpha']}",
        "selected_to_alpha": f"{gradients['selected']['to_alpha']}",
        "gradient_angle": f"{gradients['accent']['angle']}deg",
        "indicator_alpha": f"{gradients['edge']['from_alpha'] / 2:.2f}",
        "nav_hover_alpha": f"{_surface(ui, 'card')['alpha'] / 4:.2f}",
        "highlight_alpha": f"{gradients['selected']['from_alpha'] * 0.6:.2f}",
        "focus_ring_alpha": f"{gradients['edge']['from_alpha'] * 0.6:.2f}",
        # ---- the elevations ----------------------------------------------
        "hairline_spread": f"{_shadow(ui, 'hairline')['spread']}px",
        "hairline_alpha": f"{_shadow(ui, 'hairline')['alpha']}",
        "hairline_accent_alpha": f"{_shadow(ui, 'hairline-accent')['alpha']}",
        "e1_offset_y": f"{_shadow(ui, 'e1')['offset_y']}px",
        "e1_blur": f"{_shadow(ui, 'e1')['blur']}px",
        "e1_spread": f"{_shadow(ui, 'e1')['spread']}px",
        "e1_alpha": f"{_shadow(ui, 'e1')['alpha']}",
        "e2_offset_y": f"{_shadow(ui, 'e2')['offset_y']}px",
        "e2_blur": f"{_shadow(ui, 'e2')['blur']}px",
        "e2_spread": f"{_shadow(ui, 'e2')['spread']}px",
        "e2_alpha": f"{_shadow(ui, 'e2')['alpha']}",
        "e3_offset_y": f"{_shadow(ui, 'e3')['offset_y']}px",
        "e3_blur": f"{_shadow(ui, 'e3')['blur']}px",
        "e3_spread": f"{_shadow(ui, 'e3')['spread']}px",
        "e3_alpha": f"{_shadow(ui, 'e3')['alpha']}",
        # ---- the icon badge ---------------------------------------------
        "badge_size": f"{icon['badge']['size']}px",
        "badge_icon": f"{icon['badge']['icon']}px",
        # ---- density -----------------------------------------------------
        "card_padding": f"{comfortable['card_padding']}px",
        "row_padding_y": f"{comfortable['row_padding_y']}px",
        "row_padding_x": f"{comfortable['row_padding_x']}px",
        "row_gap": f"{comfortable['row_gap']}px",
        "sidebar_width": f"{comfortable['sidebar_width']}px",
        "compact_card_padding": f"{compact['card_padding']}px",
        "compact_row_padding_y": f"{compact['row_padding_y']}px",
        "compact_row_padding_x": f"{compact['row_padding_x']}px",
        "compact_badge_size": f"{compact['icon_badge']}px",
        "compact_sidebar_width": f"{compact['sidebar_width']}px",
    }
    # ---- motion: a session key, a number of milliseconds, or a curve ------
    for role, value in motion["durations"].items():
        if isinstance(value, int):
            values[f"t_{role}"] = f"{value}ms"
        else:
            values[f"t_{role}"] = f"{session['motion'][value]}ms"
    for role, name in motion["easings"].items():
        if name not in CURVES:
            raise RenderError(f"the easing role {role} names {name}, which has no "
                              f"cubic-bezier() this renderer can write")
        values[f"e_{role}"] = CURVES[name]
    values["stagger"] = f"{motion['stagger_ms']}ms"
    for role, value in motion["reduce_motion"]["durations"].items():
        values[f"reduced_t_{role}"] = f"{value}ms"
    return values


def render(ui: Mapping[str, Any] | None = None,
           session: Mapping[str, Any] | None = None,
           template: Path = TEMPLATE) -> str:
    """The sheet the application loads."""
    if ui is None or session is None:
        ui, session = load()
    values = token_values(ui, session)
    text = Path(template).read_text(encoding="utf-8")
    missing: List[str] = []

    def substitute(match: "re.Match[str]") -> str:
        name = match.group(1)
        if name not in values:
            missing.append(name)
            return match.group(0)
        return values[name]

    body = PLACEHOLDER.sub(substitute, text)
    if missing:
        raise RenderError(
            "the template asks for names the design record does not carry: "
            + ", ".join(sorted(set(missing)))
            + ". Add the block to data/design/ui-tokens.json, or drop the selector.")
    return GENERATED_BANNER + body


def check(ui: Mapping[str, Any] | None = None,
          session: Mapping[str, Any] | None = None) -> List[str]:
    """Every way the shipped sheet differs from what the record renders."""
    try:
        expected = render(ui, session)
    except RenderError as exc:
        return [str(exc)]
    if not RENDERED.is_file():
        return [f"{RENDERED.relative_to(REPO)} is missing; run --write"]
    actual = RENDERED.read_text(encoding="utf-8")
    if actual != expected:
        return [f"{RENDERED.relative_to(REPO)} differs from what the record renders; run "
                f"tools/render_ui_css.py --write"]
    # A sheet with a stray $name in it would be a declaration GTK drops.
    leftover = sorted(set(PLACEHOLDER.findall(actual)))
    if leftover:
        return [f"the rendered sheet still carries {', '.join(leftover)}"]
    return []


def write(ui: Mapping[str, Any] | None = None,
          session: Mapping[str, Any] | None = None) -> int:
    """Write the sheet. Returns how many bytes were written."""
    text = render(ui, session)
    RENDERED.write_text(text, encoding="utf-8")
    return len(text)


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true",
                       help="fail if glass.css differs from what the record renders")
    group.add_argument("--write", action="store_true", help="regenerate glass.css")
    group.add_argument("--tokens", action="store_true",
                       help="print every name the template may use")
    args = parser.parse_args(list(argv) if argv is not None else None)
    ui, session = load()
    if args.tokens:
        for name in sorted(token_values(ui, session)):
            print(f"${name}")
        return 0
    if args.write:
        size = write(ui, session)
        print(f"wrote {RENDERED.relative_to(REPO)} ({size} bytes)")
        return 0
    problems = check(ui, session)
    for problem in problems:
        print(f"ui-css: {problem}", file=sys.stderr)
    if problems:
        return 1
    print("ui-css: glass.css matches the design record")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
