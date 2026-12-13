# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The interface's own numbers, read out of the design records.

Three files describe what this window looks like, and none of them is drawn from
memory:

* ``data/design/ui-tokens.json`` -- the grid, the radius tiers, the surface alphas, the
  elevations, the type scale, the badge geometry, the gradients, the motion durations,
  the two density modes and the bar's ranges.
* ``data/design/ui-icons.json`` -- every glyph the window may draw, and the Adwaita name
  each one replaces.
* ``data/design/adwaita.json`` -- the closed lists of icon names, style classes and CSS
  properties, which is what a plan is checked against before it is drawn.

**Why a service and not constants.** A widget that wrote ``32`` where the badge size goes
would be a copy of a number that lives in a record, and the copy is the one nobody
updates. :func:`token` walks the dotted path a caller names and raises
:class:`DesignError` when the record does not carry it -- so a misspelling is one
sentence at the point of use rather than a widget drawn at a default size with no
explanation.

**Why the values are cached.** These are read on every row of every page while the
window is built, and they cannot change while the window is open: the record is
repository data, not a settings file. :func:`_record` caches per (record, root), so a
test that points ``root`` somewhere else gets that root's answer and the window's own
reads stay one read.

**What is not here.** No widget, no toolkit import, no display. This module answers
numbers and names on a machine with no GTK at all, which is what lets the token maths
be tested -- the badge size, the density mode, the type size -- without a screenshot.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

from .. import paths

__all__ = (
    "DesignError", "TOKENS_RECORD", "ICONS_RECORD", "STYLE_RECORD",
    "record", "token", "tokens", "badge_tint", "badge_size", "row_height",
    "density_class", "density", "type_style", "motion_ms", "icon_file",
    "icon_theme_dirs", "group_layouts", "group_classes", "empty_state",
    "EMPTY_STATES", "EMPTY_ICONS",
)

TOKENS_RECORD = "ui-tokens.json"
ICONS_RECORD = "ui-icons.json"
STYLE_RECORD = "adwaita.json"

#: One cache entry per (record, root), because a test points ``root`` at a fixture and
#: expects that fixture's numbers while the window keeps reading the checkout's.
_CACHE: Dict[Tuple[str, str], Dict[str, Any]] = {}

#: The sentinel :func:`token` uses to tell "no default was given" from "the default is
#: ``None``". A caller that wants ``None`` back for a missing token has to say so.
_MISSING = object()


class DesignError(RuntimeError):
    """A design number or name the record does not carry.

    Raised rather than defaulted: a widget drawn at the wrong size because a token name
    was misspelt is a visual bug with no sentence anywhere, and this is the sentence.
    """


# ------------------------------------------------------------------- the records


def record(name: str, root: Optional[Path] = None) -> Dict[str, Any]:
    """One design record, parsed and cached.

    :param name: a file name under ``data/design/``, e.g. ``"ui-tokens.json"``.
    :param root: the repository root to read from. Defaults to the checkout this
        module was imported from.
    """
    import json  # noqa: PLC0415 - only read when a record is asked for

    key = (str(name), str(root) if root else "")
    if key not in _CACHE:
        try:
            path = paths.design_file(str(name), root)
        except paths.PathError as exc:  # a record that does not ship
            raise DesignError(str(exc)) from exc
        try:
            parsed = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise DesignError(f"{path} is not readable JSON: {exc}") from exc
        if not isinstance(parsed, dict):
            raise DesignError(f"{path} is not a JSON object, so it names no design")
        _CACHE[key] = parsed
    return _CACHE[key]


def tokens(root: Optional[Path] = None) -> Dict[str, Any]:
    """``data/design/ui-tokens.json``, the record every number below comes out of."""
    return record(TOKENS_RECORD, root)


def token(dotted: str, root: Optional[Path] = None,
          default: Any = _MISSING) -> Any:
    """One number or name from the token record, by dotted path.

    ``token("icon.badge.size")`` answers ``32``. A path the record does not carry raises
    :class:`DesignError` unless a ``default`` is given, and the default is explicit at
    the call site so a missing token is never silently a zero.
    """
    node: Any = tokens(root)
    walked: List[str] = []
    for part in str(dotted).split("."):
        walked.append(part)
        if isinstance(node, Mapping) and part in node:
            node = node[part]
            continue
        if isinstance(node, list) and part.isdigit() and int(part) < len(node):
            node = node[int(part)]
            continue
        if default is not _MISSING:
            return default
        raise DesignError(
            f"{TOKENS_RECORD} has no token {'/'.join(walked)!r}; it stops at "
            f"{'/'.join(walked[:-1]) or '<root>'}")
    return node


# --------------------------------------------------------------------- the badge


def badge_tint(category: str, root: Optional[Path] = None) -> Tuple[str, str]:
    """The two stops of a badge gradient, by the row's category.

    A category the record does not name gets ``neutral`` rather than an exception: the
    badge is drawn behind a row that exists for a reason, and a wrong colour is a smaller
    fault than a row that fails to draw. :func:`badge_categories` lists what is known, and
    ``tests/test_part_ui_widgets.py`` asserts every category a page names is in it.
    """
    tints = token("icon.tints", root)
    chosen = tints.get(str(category or "")) or tints.get("neutral") or {}
    return str(chosen.get("from") or "#8b95ff"), str(chosen.get("to") or "#5eead4")


def badge_categories(root: Optional[Path] = None) -> Tuple[str, ...]:
    """Every category a badge gradient is recorded for."""
    return tuple(str(name) for name in token("icon.tints", root))


def badge_size(root: Optional[Path] = None, density_mode: str = "") -> int:
    """The badge's square, in the chosen density mode."""
    mode = density_mode or token("density.default", root)
    return int(density(mode, root)["icon_badge"])


# ------------------------------------------------------------------- the density


def density(mode: str = "", root: Optional[Path] = None) -> Dict[str, Any]:
    """One density mode's measurements, or the default mode's when none is named."""
    modes = token("density.modes", root)
    chosen = str(mode or token("density.default", root))
    if chosen not in modes:
        raise DesignError(f"{chosen} is not a density mode; the modes are "
                          f"{', '.join(sorted(modes))}")
    return dict(modes[chosen])


def density_modes(root: Optional[Path] = None) -> Tuple[str, ...]:
    """Every density mode the record carries, default first."""
    modes = token("density.modes", root)
    default = str(token("density.default", root))
    return (default,) + tuple(name for name in modes if name != default)


def density_class(mode: str = "", root: Optional[Path] = None) -> str:
    """The style class for a density mode: ``"iarch-density-compact"``, or ``""``.

    Empty for the default mode on purpose. Comfortable is the shape the sheet draws
    without being asked, so adding a class for it would mean a second copy of every
    measurement in ``glass.css`` waiting to disagree with the first.
    """
    chosen = str(mode or token("density.default", root))
    if chosen not in token("density.modes", root):
        raise DesignError(f"{chosen} is not a density mode")
    return "" if chosen == str(token("density.default", root)) else f"iarch-density-{chosen}"


def row_height(mode: str = "", root: Optional[Path] = None) -> int:
    """A row's minimum height in the chosen density mode."""
    return int(density(mode, root)["row_min_height"])


# ---------------------------------------------------------------------- the type


def type_style(role: str, root: Optional[Path] = None) -> Dict[str, Any]:
    """One role of the type scale, with the pixel size the font record gives it.

    The record names the size by role (``"xl"``) and joins ``tokens.json:font.sizes`` for
    the number, so this resolves one into the other and answers both: ``role`` is what a
    stylesheet class says, ``px`` is what a label is measured against.
    """
    scale = token("type.scale", root)
    if role not in scale:
        raise DesignError(f"{role} is not a type role; the roles are "
                          f"{', '.join(sorted(scale))}")
    entry = dict(scale[role])
    sizes = record("tokens.json", root).get("font", {}).get("sizes", {})
    entry["px"] = sizes.get(str(entry.get("size")), None)
    return entry


def motion_ms(name: str, root: Optional[Path] = None) -> int:
    """One motion duration in milliseconds: ``page``, ``hover``, ``toggle``, ..."""
    motion = token("motion", root)
    for key in (f"{name}_ms", name):
        value = motion.get(key)
        if isinstance(value, (int, float)):
            return int(value)
            # (unreachable, kept explicit so the loop reads as a lookup)
    for key, value in motion.items():
        if isinstance(value, Mapping) and name in value:
            found = value[name]
            if isinstance(found, (int, float)):
                return int(found)
    raise DesignError(f"{TOKENS_RECORD} records no duration called {name!r}")


# --------------------------------------------------------------------- the icons


def icon_file(name: str, system: bool = True) -> str:
    """The file name a symbolic icon is vendored as: ``iarch-home-symbolic.svg``."""
    stem = str(name or "").strip()
    if not stem:
        raise DesignError("an icon with no name")
    if stem.startswith("iarch-"):
        return stem if stem.endswith(".svg") else f"{stem}.svg"
    suffix = "-symbolic" if system else ""
    return f"iarch-{stem}{suffix}.svg"


def icon_theme_dirs(root: Optional[Path] = None) -> Tuple[Path, ...]:
    """Every directory an icon lookup should search, most specific first.

    ``assets/icons`` holds the generated set, ``assets/icons/shell`` the shell's; the
    order matters because :meth:`Gtk.IconTheme.add_search_path` appends and the *first*
    theme that has a name wins. The generated set comes first so the vendored glyph is
    always the one drawn rather than whichever Adwaita icon happens to share a name.
    """
    base = (root or paths.repo_root()) / "assets" / "icons"
    return tuple(path for path in (base, base / "shell") if path.is_dir())


def icon_names(root: Optional[Path] = None) -> Tuple[str, ...]:
    """Every icon this application may draw, by its own name (no prefix, no suffix)."""
    return tuple(str(name) for name in record(ICONS_RECORD, root).get("icons", {}))


def aliases(root: Optional[Path] = None) -> Dict[str, Any]:
    """The Adwaita name each icon replaces, for the fallback chain.

    Each value is either the vendored icon's name or a record entry carrying it under
    ``icon`` with the sentence ``why`` the alias exists. Both shapes are accepted because
    the map grew from strings to entries, and a reader that refused the older shape would
    be a reader that broke on a record it had itself written.
    """
    block = record(ICONS_RECORD, root).get("alias_of_adwaita") or {}
    return {str(key): value for key, value in block.items()}


def icon_chain(name: str, root: Optional[Path] = None) -> Tuple[str, ...]:
    """The names to try for one icon, in order, when it is looked up by name.

    Three steps, and each one exists for a different failure: the vendored symbol (what
    the design system draws), the Adwaita name it replaces (so a machine whose theme
    lacks the vendored file still shows a glyph rather than a broken square), and the
    generic ``image-missing`` (so the last step is a picture of a missing icon rather
    than a hole in the layout).
    """
    stem = str(name or "").strip()
    for suffix in ("-symbolic", ".svg"):
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)]
    if stem.startswith("iarch-"):
        stem = stem[len("iarch-"):]
    table = aliases(root)
    replaced = table.get(stem) or table.get(f"{stem}-symbolic") or ""
    # What the alias map says the Adwaita name is drawn *by*, when it says anything: the
    # map's value is ``{"icon": "home", ...}``, and a page icon such as
    # ``user-home-symbolic`` is drawn by the vendored ``home`` rather than by a file named
    # after the Adwaita name. Without this step the first name in the chain would be a
    # file that does not exist, and the sidebar would show the fallback glyph.
    by = ""
    if isinstance(replaced, Mapping):
        by = str(replaced.get("icon") or "")
    elif isinstance(replaced, str):
        by = replaced
    vendored = f"iarch-{by or stem}-symbolic"
    chain = [vendored]
    adwaita = f"{stem}-symbolic" if not stem.endswith("-symbolic") else stem
    if adwaita != vendored:
        chain.append(adwaita)
    chain.append("image-missing")
    return tuple(chain)


# --------------------------------------------------------------------- the groups


def group_layouts(root: Optional[Path] = None) -> Tuple[str, ...]:
    """Every group layout the interface draws, in the order the record lists them."""
    return tuple(str(name) for name in token("groups.layouts", root))


def group_classes(layout: str, root: Optional[Path] = None) -> Tuple[str, ...]:
    """The style classes a group layout adds, and no others."""
    layouts = token("groups.layouts", root)
    if layout not in layouts:
        raise DesignError(f"{layout} is not a group layout; the layouts are "
                          f"{', '.join(sorted(layouts))}")
    return tuple(str(name) for name in layouts[layout].get("classes") or ())


# ------------------------------------------------------------------ empty states

#: What each empty state says, and the glyph it says it with. The *kind* is
#: ``ui-tokens.json:empty_states.kinds``; the sentence is here because a sentence is a
#: string a translator edits and a number is not, and the two live in different files for
#: that reason. A page that has nothing to draw names one of these instead of drawing an
#: empty card, which is what a person reads as a broken page.
EMPTY_STATES: Dict[str, Dict[str, str]] = {
    "empty": {
        "icon": "inbox-symbolic",
        "title": "Nothing here yet",
        "body": "This list fills in as the session reports something to put in it.",
    },
    "error": {
        "icon": "dialog-error-symbolic",
        "title": "That could not be read",
        "body": "The file or the command behind this page answered with an error "
                "rather than with a value.",
    },
    "busy": {
        "icon": "process-working-symbolic",
        "title": "Still reading",
        "body": "The answer is on its way; this page will fill in when it arrives.",
    },
    "denied": {
        "icon": "dialog-password-symbolic",
        "title": "Not permitted",
        "body": "This machine would not answer without a permission this application "
                "does not ask for.",
    },
}

#: The one glyph a broken state is drawn with, kept beside the four above so a page naming
#: a kind cannot name an icon the set does not have.
EMPTY_ICONS: Tuple[str, ...] = tuple(
    sorted({entry["icon"] for entry in EMPTY_STATES.values()}))


def empty_state(kind: str, root: Optional[Path] = None) -> Dict[str, str]:
    """One empty state's sentence and glyph. Refuses a kind the record does not list."""
    kinds = tuple(str(name) for name in token("empty_states.kinds", root))
    if kind not in kinds:
        raise DesignError(f"{kind} is not an empty state; the kinds are "
                          f"{', '.join(kinds)}")
    return dict(EMPTY_STATES[kind])


def empty_kinds(root: Optional[Path] = None) -> Tuple[str, ...]:
    """Every empty state kind the token record lists."""
    return tuple(str(name) for name in token("empty_states.kinds", root))
