#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Generate one `hl.layer_rule` per shell surface, from the active pack.

Inputs
    A resolved theme pack's ``hypr.json`` (the ``layer_rules`` array), the tokens in
    ``data/design/tokens.json`` for the effect vocabulary, and the surface names the
    shell actually creates, read out of ``services/SurfaceHost.qml``.

Outputs
    A Lua module of ``hl.layer_rule(...)`` calls, and a JSON report for the shell's
    own use. Never a file the user edited: this is generated like the rest of
    ``.config/hypr/generated/``.

Why the names come from the tree
    A hard-coded list of namespaces is a list that stops matching the shell the day
    someone adds a surface. ``SurfaceHost.qml`` instantiates every surface, and
    ``SurfaceWindow.qml`` builds its namespace as ``ishell-<surfaceName>``, so the
    names are read from there and a surface added without a rule is a finding
    rather than a silent gap.

Why the effects are validated twice
    Once against the pack schema, which is what a pack author edits against, and
    once here against ``tokens.hyprland.layer_rule_effects``, which is the record of
    what Hyprland actually honours. Hyprland ignores an unknown layer-rule effect
    with a warning nobody reads, so a typo ships a rule that does nothing.

Usage
    python3 iarch/cli/gen_layer_rules_lua.py --print
    python3 iarch/cli/gen_layer_rules_lua.py --write
    python3 iarch/cli/gen_layer_rules_lua.py --check
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from iarch.lib import configstore  # noqa: E402

SURFACE_HOST = ROOT / "iarch" / "shell" / "services" / "SurfaceHost.qml"
TOKENS = ROOT / "data" / "design" / "tokens.json"
PACK = ROOT / "data" / "themes" / "dynamic-reference" / "hypr.json"
OUTPUT = ROOT / ".config" / "hypr" / "generated" / "layer_rules.lua"

#: The module name is underscored because Lua resolves require("generated.layer_rules")
#: to generated/layer_rules.lua: a hyphen cannot appear in a module name.
#: How SurfaceWindow.qml builds the namespace. One place, so a change there fails
#: the test that compares this against the file rather than silently disagrees.
NAMESPACE_PREFIX = "ishell-"

#: The layer a shell surface belongs on and whether it takes input are not pack
#: decisions -- a bar that cannot be clicked is broken -- so they are fixed here.
#: ``blur`` and the rest come from the pack.
_LAYER = {
    "bar": ("top", True),
    "dock": ("top", True),
    "overview": ("overlay", True),
    "sidebar-left": ("top", True),
    "sidebar-right": ("top", True),
    "osk": ("overlay", True),
}

#: Pack effects that are numbers or strings rather than booleans, so the Lua is
#: emitted with the right literal instead of ``true`` for everything.
_NUMERIC = frozenset({"ignore_alpha", "order"})
_TEXTUAL = frozenset({"animation"})


def shell_surfaces(text: str) -> List[str]:
    """Every surface name SurfaceHost.qml instantiates, in file order."""
    names: List[str] = []
    for match in re.finditer(r'surfaceName:\s*"([a-z0-9-]+)"', text):
        if match.group(1) not in names:
            names.append(match.group(1))
    return names


def namespace_for(surface: str) -> str:
    return NAMESPACE_PREFIX + surface


def _lua(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    raise ValueError(f"cannot emit {value!r} into Lua")


def _ordered(effects: Dict[str, Any]) -> List[tuple]:
    """Sorted, so a pack that reorders its keys does not rewrite the file."""
    return sorted(effects.items(), key=lambda item: item[0])


def validate(pack: Dict[str, Any], allowed: Sequence[str]) -> List[str]:
    """Every reason a pack cannot be emitted, in words, not a first exception."""
    problems: List[str] = []
    rules = pack.get("layer_rules", [])
    if not isinstance(rules, list):
        return ["layer_rules is not a list"]
    seen = set()
    for entry in rules:
        if not isinstance(entry, dict):
            problems.append("a layer rule is not an object")
            continue
        namespace = entry.get("namespace", "")
        if not isinstance(namespace, str) or not namespace:
            problems.append("a layer rule has no namespace")
            continue
        if namespace in seen:
            problems.append(f"{namespace} has two rules; the second would win and the "
                            "first would be dead weight")
        seen.add(namespace)
        effects = entry.get("effects")
        if not isinstance(effects, dict) or not effects:
            problems.append(f"{namespace} has no effects")
            continue
        for name, value in effects.items():
            if name not in allowed:
                problems.append(f"{namespace} uses {name!r}, which is not one of "
                                f"Hyprland's {len(allowed)} layer-rule effects")
            if name in _NUMERIC and not isinstance(value, (int, float)):
                problems.append(f"{namespace}.{name} must be a number")
            if name in _TEXTUAL and not isinstance(value, str):
                problems.append(f"{namespace}.{name} must be a string")
            if name not in _NUMERIC | _TEXTUAL and not isinstance(value, bool):
                problems.append(f"{namespace}.{name} must be true or false")
    return problems


def missing(surfaces: Sequence[str], pack: Dict[str, Any]) -> List[str]:
    """Shell surfaces the pack says nothing about.

    Not an error: a pack that omits a surface leaves Hyprland's own behaviour in
    place, which is what a pack written before this part should do. It is a finding
    because a *frosted* bar beside an unfrosted overview is a bug the author cannot
    see from the JSON.
    """
    named = {entry.get("namespace") for entry in pack.get("layer_rules", [])
             if isinstance(entry, dict)}
    return [namespace_for(surface) for surface in surfaces
            if namespace_for(surface) not in named]


def render(pack: Dict[str, Any], surfaces: Sequence[str], allowed: Sequence[str],
           source: str) -> str:
    problems = validate(pack, allowed)
    if problems:
        raise ValueError("; ".join(problems))
    lines = [
        "-- GENERATED BY iArch. DO NOT EDIT. Change settings in iArch Settings.",
        "-- Source: " + source + " (layer_rules)",
        "-- Verified against Hyprland v0.57.2; hl.layer_rule takes one table -- a name,",
        "-- a match namespace, then the effects recorded in data/design/tokens.json.",
        "-- A namespace no surface creates is harmless; a missing one is a surface",
        "-- without its frost.",
        "",
    ]
    for entry in pack.get("layer_rules", []):
        namespace = entry["namespace"]
        surface = namespace[len(NAMESPACE_PREFIX):] if namespace.startswith(
            NAMESPACE_PREFIX) else namespace
        layer, keyboard = _LAYER.get(surface, ("top", True))
        # One table, not two arguments: Hyprland v0.57.2's hlLayerRule refuses
        # anything but a table -- `hl.layer_rule("iarch-ishell-bar", {...})` is
        # reported as "hl.layer_rule: argument must be a table" four times on a
        # session and every rule is dropped, so no surface gets its frost.
        lines.append("hl.layer_rule({")
        lines.append(f"    name = {_lua('iarch-' + namespace)},")
        lines.append(f"    match = {{ namespace = {_lua(namespace)} }},")
        for name, value in _ordered(entry["effects"]):
            lines.append(f"    {name} = {_lua(value)},")
        lines.append("})")
        # The layer and input fields are the shell's, not the pack's: recorded here
        # so the emitted module says everything a surface needs in one place.
        lines.append(f"-- layer={layer} keyboard={_lua(keyboard)} for {surface}")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def report(pack: Dict[str, Any], surfaces: Sequence[str], allowed: Sequence[str]) -> Dict[str, Any]:
    return {
        "surfaces": [namespace_for(surface) for surface in surfaces],
        "ruled": [entry["namespace"] for entry in pack.get("layer_rules", [])
                  if isinstance(entry, dict)],
        "missing": missing(surfaces, pack),
        "problems": validate(pack, allowed),
        "effects_allowed": list(allowed),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--print", action="store_true", dest="show")
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    group.add_argument("--report", action="store_true")
    parser.add_argument("--pack", type=Path, default=PACK)
    args = parser.parse_args(argv)

    tokens = json.loads(TOKENS.read_text(encoding="utf-8"))
    allowed = tokens["hyprland"]["layer_rule_effects"]
    pack = json.loads(args.pack.read_text(encoding="utf-8"))
    surfaces = shell_surfaces(SURFACE_HOST.read_text(encoding="utf-8"))
    if not surfaces:
        print("layer-rules: SurfaceHost.qml declares no surfaces", file=sys.stderr)
        return 1

    problems = validate(pack, allowed)
    if problems:
        for problem in problems:
            print("layer-rules: " + problem, file=sys.stderr)
        return 1

    if args.report:
        print(json.dumps(report(pack, surfaces, allowed), indent=2))
        return 0

    rendered = render(pack, surfaces, allowed, str(args.pack.relative_to(ROOT)))
    if args.show:
        print(rendered, end="")
        return 0
    if args.check:
        if not OUTPUT.is_file():
            print(f"layer-rules: {OUTPUT.relative_to(ROOT)} does not exist", file=sys.stderr)
            return 1
        if OUTPUT.read_text(encoding="utf-8") != rendered:
            print(f"layer-rules: {OUTPUT.relative_to(ROOT)} does not match a fresh render",
                  file=sys.stderr)
            return 1
        gaps = missing(surfaces, pack)
        print(f"layer-rules: {OUTPUT.relative_to(ROOT)} matches the pack "
              f"({len(pack.get('layer_rules', []))} rules, {len(surfaces)} surfaces"
              + (f", {len(gaps)} surface(s) unruled" if gaps else "") + ")")
        return 0
    configstore.atomic_write(OUTPUT, rendered)
    print(f"layer-rules: wrote {OUTPUT.relative_to(ROOT)} "
          f"({len(pack.get('layer_rules', []))} rules)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
