#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Render ``assets/icons`` from the icon record, and check it against the record.

The application draws an icon by name. A name that is not on disk renders as a
missing-image square, and a missing square in a sidebar is a bug nobody can read a
stack trace for. So the names come from one record, ``data/design/ui-icons.json``,
and this tool turns each of them into the two files a freedesktop icon theme needs:

* ``assets/icons/iarch-<name>-symbolic.svg`` — the symbolic icon, which is what the
  application asks for by name;
* ``assets/icons/iarch-<name>.svg`` — the full-colour icon a gradient badge shows.

**Where the geometry comes from.** Each entry carries the outline it was read from and
the licence that outline is under. The outlines are the Lucide set (ISC) with its
Feather-derived icons under MIT, plus four Simple Icons brand marks under CC0. Nothing
here is drawn from memory: the record quotes the upstream, the licence and the exact
element list, and :func:`check` refuses a shape whose element or attribute is not in
:data:`SHAPES` — so the SVG a person gets is the geometry that was reviewed, not a
line this tool invented.

**Colour.** A Lucide outline is stroke-only with ``fill="none"``, which is exactly what
a symbolic icon needs, so no colour is rewritten and the record has no colour in it.
The full-colour rendering paints the badge's gradient *behind* the same outline and
gives it a white stroke; that is the only difference between the two files.

    python3 tools/vendor_icons.py --check     # CI: fail if assets/icons differs
    python3 tools/vendor_icons.py --write     # (re)generate the SVG set
    python3 tools/vendor_icons.py --names     # print every name the set defines

``--check`` is also what ``tests/test_icons.py`` runs, so a record entry added without
regenerating the files fails the build, and a file edited by hand fails too.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

REPO = Path(__file__).resolve().parent.parent
RECORD = REPO / "data" / "design" / "ui-icons.json"
ICON_DIR = REPO / "assets" / "icons"

PREFIX = "iarch-"
SUFFIX = "-symbolic"

#: The licences a vendored outline may carry, and the name ``branding/notices.json``
#: uses for each. An entry naming anything else is refused, because credit that cannot
#: be spelled the same way in two places is credit that will disagree with itself.
LICENSES: Dict[str, str] = {
    "ISC": "ISC License",
    "MIT": "MIT License",
    "CC0-1.0": "CC0 1.0 Universal",
    "GPL-3.0-or-later": "GNU General Public License v3.0 or later",
}

#: The element names and attributes a vendored outline may use. A Lucide path is a
#: ``d`` attribute and nothing else, and constraining the set is what makes "the file
#: is the geometry that was reviewed" a check rather than a claim: a ``<script>``, an
#: ``onclick``, a ``style`` or a ``fill`` per shape would all be refused here.
SHAPES: Dict[str, Tuple[str, ...]] = {
    "path": ("d",),
    "circle": ("cx", "cy", "r"),
    "ellipse": ("cx", "cy", "rx", "ry"),
    "line": ("x1", "y1", "x2", "y2"),
    "polyline": ("points",),
    "rect": ("x", "y", "width", "height", "rx", "ry"),
}

#: A ``d`` attribute is a number soup with a small alphabet. Anything outside it is not
#: path data, and a path that is not path data is a file a renderer will drop.
PATH_ALPHABET = set("0123456789.,- mMlLhHvVcCsSqQtTaAzZ")
_COORD = re.compile(r"-?\d+(?:\.\d+)?")

#: The two renderings of one geometry. ``symbolic`` is what GTK draws recoloured by the
#: widget's foreground, so it has no colour of its own; ``full`` is what a badge shows,
#: so it sits on the badge's gradient with a white stroke.
SYMBOLIC_HEAD = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" '
    'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
    'stroke-linecap="round" stroke-linejoin="round">')
FULL_HEAD = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
    'viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round">')

#: How far outside the 24×24 viewBox a coordinate may sit before the icon is clipped.
#: Zero: Lucide's own figures stay inside it, and an icon that paints past its box is a
#: badge with a line through the label beside it.
VIEWBOX = (0.0, 0.0, 24.0, 24.0)


class IconError(RuntimeError):
    """The record and the files on disk disagree. The message is the difference."""


def load(path: Path = RECORD) -> Dict[str, Any]:
    """The record, parsed."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def entries(record: Dict[str, Any]) -> List[Tuple[str, Dict[str, Any]]]:
    """Every icon in the record, in the order the record lists it."""
    return [(str(name), body) for name, body in record["icons"].items()]


def names(record: Dict[str, Any] | None = None) -> List[str]:
    """Every icon name the set defines, without the ``iarch-`` prefix and suffix."""
    return [name for name, _ in entries(record if record is not None else load())]


def shape_attributes(shape: Dict[str, Any]) -> str:
    """One reviewed shape as the attributes that go in the file, in record order."""
    kind = str(shape.get("kind", ""))
    if kind not in SHAPES:
        raise IconError(f"a shape of kind {kind!r} is not one this set draws; the "
                        f"kinds are {', '.join(SHAPES)}")
    allowed = SHAPES[kind]
    unknown = [key for key in shape if key != "kind" and key not in allowed]
    if unknown:
        raise IconError(f"a {kind} carries {', '.join(unknown)}, which is not an "
                        f"attribute of a {kind} in this set ({', '.join(allowed)})")
    missing = [key for key in allowed if key not in shape and kind != "rect"]
    if kind == "rect":
        missing = [key for key in ("x", "y", "width", "height") if key not in shape]
    if missing:
        raise IconError(f"a {kind} is missing {', '.join(missing)}")
    return " ".join(f'{key}="{shape[key]}"' for key in shape if key != "kind")


def shape_problems(shape: Dict[str, Any]) -> List[str]:
    """Every way one shape would not render inside the 24×24 box."""
    found: List[str] = []
    kind = str(shape.get("kind", ""))
    if kind == "path":
        data = str(shape.get("d", ""))
        if not data:
            return ["a path has no data"]
        stray = sorted({character for character in data if character not in PATH_ALPHABET})
        if stray:
            found.append(f"a path carries {''.join(stray)!r}, which is not path data")
    if kind == "polyline":
        if not str(shape.get("points", "")).strip():
            found.append("a polyline has no points")
    numbers: List[float] = []
    for key in ("cx", "cy", "r", "rx", "ry", "x", "y", "width", "height",
                "x1", "y1", "x2", "y2"):
        if key in shape:
            try:
                numbers.append(float(shape[key]))
            except (TypeError, ValueError):
                found.append(f"a {kind} has a non-numeric {key}: {shape[key]!r}")
    if kind == "polyline":
        numbers.extend(float(value) for value in _COORD.findall(str(shape.get("points", ""))))
    low, high = min(VIEWBOX), max(VIEWBOX)
    outside = [value for value in numbers if value < low - 0.01 or value > high + 0.01]
    if outside:
        found.append(f"a {kind} reaches {min(outside)}–{max(outside)}, outside the "
                     f"{int(low)}×{int(high)} box, so the badge would clip it")
    return found


def svg_for(body: Dict[str, Any], *, full: bool) -> str:
    """One geometry as the SVG text for that rendering."""
    parts = [FULL_HEAD if full else SYMBOLIC_HEAD]
    for shape in body["shapes"]:
        kind = str(shape["kind"])
        if kind == "dot":
            # A filled dot is the one shape that is filled in the symbolic rendering
            # too: a one-pixel ring at 16px is a smudge, and a dot is what says "this
            # is the current one" in a sidebar.
            parts.append(f'<circle cx="{shape["cx"]}" cy="{shape["cy"]}" '
                         f'r="{shape["r"]}" fill="currentColor" stroke="none"/>')
            continue
        parts.append(f"<{kind} {shape_attributes(shape)}/>")
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def rendered(record: Dict[str, Any]) -> Dict[str, str]:
    """The whole set as ``{file name: contents}``, for writing and for checking.

    Two files per icon, plus one alias file per Adwaita name in
    :data:`~data.design.ui-icons.json`'s ``alias_of_adwaita`` map. The alias file is the
    mechanism the search path needs: the application asks for ``user-home-symbolic``, and
    ``assets/icons/user-home-symbolic.svg`` is what answers, drawing the vendored icon.
    """
    files: Dict[str, str] = {}
    for name, body in entries(record):
        files[f"{PREFIX}{name}{SUFFIX}.svg"] = svg_for(body, full=False)
        files[f"{PREFIX}{name}.svg"] = svg_for(body, full=True)
    icons = dict(entries(record))
    for alias, body in record.get("alias_of_adwaita", {}).items():
        target = icons.get(str(body.get("icon")))
        if target is None:
            raise IconError(f"{alias} aliases {body.get('icon')!r}, which is not an icon "
                            f"this record defines")
        files[f"{alias}.svg"] = svg_for(target, full=False)
    return files


def record_problems(record: Dict[str, Any]) -> List[str]:
    """Every way the record itself fails, before any file is compared."""
    found: List[str] = []
    if record.get("version") != 1:
        found.append(f"the record is version {record.get('version')}, not 1")
    for name, body in entries(record):
        where = f"icon {name!r}"
        if not name or name != name.lower() or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            found.append(f"{name!r} is not a lowercase hyphenated icon name")
        licence = str(body.get("license", ""))
        if licence not in LICENSES:
            found.append(f"{where} carries the licence {licence!r}, which is not one "
                         f"this record's notices know: {', '.join(sorted(LICENSES))}")
        for key in ("source", "upstream", "used_for"):
            if not str(body.get(key, "")).strip():
                found.append(f"{where} does not say its {key}")
        if not body.get("shapes"):
            found.append(f"{where} has no shapes")
        for shape in body.get("shapes", ()):
            for problem in shape_problems(shape):
                found.append(f"{where}: {problem}")
        try:
            svg_for(body, full=False)
        except IconError as exc:
            found.append(f"{where} does not draw: {exc}")
    return found


def check(record: Dict[str, Any] | None = None, directory: Path = ICON_DIR) -> List[str]:
    """Every way the files on disk differ from what the record describes."""
    record = record if record is not None else load()
    found = record_problems(record)
    expected = rendered(record)
    on_disk = ({path.name for path in directory.glob("*.svg")}
               if directory.is_dir() else set())
    for name in sorted(set(expected) - on_disk):
        found.append(f"{name} is described by the record and is not in "
                     f"{directory.relative_to(REPO) if directory.is_relative_to(REPO) else directory}")
    for name in sorted(on_disk - set(expected)):
        found.append(f"{name} is in "
                     f"{directory.relative_to(REPO) if directory.is_relative_to(REPO) else directory}"
                     f" and the record does not describe it")
    for name in sorted(set(expected) & on_disk):
        if (directory / name).read_text(encoding="utf-8") != expected[name]:
            found.append(f"{name} differs from what the record renders; run "
                         f"tools/vendor_icons.py --write")
    return found


def write(record: Dict[str, Any] | None = None, directory: Path = ICON_DIR) -> int:
    """Write the set. Returns how many files were written."""
    record = record if record is not None else load()
    directory.mkdir(parents=True, exist_ok=True)
    written = 0
    for name, text in rendered(record).items():
        path = directory / name
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
            written += 1
    return written


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true",
                       help="fail if assets/icons differs from the record")
    group.add_argument("--write", action="store_true", help="regenerate the set")
    group.add_argument("--names", action="store_true", help="print every name")
    args = parser.parse_args(list(argv) if argv is not None else None)
    record = load()
    if args.names:
        for name in names(record):
            print(f"{PREFIX}{name}{SUFFIX}")
        return 0
    if args.write:
        count = write(record)
        print(f"wrote {count} file(s) into {ICON_DIR.relative_to(REPO)}")
        return 0
    problems = check(record)
    for problem in problems:
        print(f"icons: {problem}", file=sys.stderr)
    if problems:
        return 1
    print(f"icons: {len(names(record))} icons match the record")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
