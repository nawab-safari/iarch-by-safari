# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Resolve the effective look from existing settings and theme records."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

from . import core

REPO = Path(__file__).resolve().parents[4]
DEFAULT = REPO / "data/look/default.json"


def _read(path: Path) -> Dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise core.LookError(f"cannot read look source {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise core.LookError(f"look source {path} must contain a JSON object")
    return value


def effective(home: Optional[Path] = None) -> Dict[str, Any]:
    """Return record values without introducing a second copy of active theme colours.

    A complete, schema-shaped ``~/.config/iarch/look.json`` takes precedence. The Part UI
    export envelope is otherwise read only as settings: palette and type values are resolved
    from its existing theme id and repository theme pack.
    """
    home = home or Path.home()
    record = _read(DEFAULT)
    active = home / ".config/iarch/look.json"
    settings = home / ".config/iarch/settings.json"
    if active.is_file():
        candidate = _read(active)
        if "palette" in candidate:
            core.validate_look(candidate)
            from .palette import guarded
            candidate["palette"], candidate["contrast_adjustments"] = guarded(candidate["palette"])
            return candidate
    current = _read(settings) if settings.is_file() else {}
    if active.is_file() and isinstance(_read(active).get("look"), Mapping):
        current.update(_read(active)["look"])
    theme = current.get("theme", {})
    theme_id = theme.get("colour_preset", "") if isinstance(theme, Mapping) else ""
    palette_path = REPO / "data/themes" / str(theme_id) / "palette.json"
    if palette_path.is_file():
        colors = _read(palette_path).get("colors", {})
        mapping = {"background-alt": "surface", "surface-high": "surface-high",
                   "info": "info", "danger": "error", "selection": "accent",
                   "cursor": "text", "link": "accent"}
        for role in record["palette"]:
            if role == "ansi":
                continue
            source = mapping.get(role, role)
            if source in colors:
                record["palette"][role] = colors[source]
        # The 16 terminal slots are projections of the existing theme's semantic roles,
        # not a second palette edited independently.
        base = [colors.get("background", record["palette"]["background"]),
                colors.get("error", record["palette"]["danger"]),
                colors.get("success", record["palette"]["success"]),
                colors.get("warning", record["palette"]["warning"]),
                colors.get("info", record["palette"]["info"]),
                colors.get("accent-2", record["palette"]["accent-2"]),
                colors.get("accent", record["palette"]["accent"]),
                colors.get("text-muted", record["palette"]["text-muted"])]
        record["palette"]["ansi"] = base + [colors.get("surface-high", base[0]),
            colors.get("urgent", base[1]), colors.get("success", base[2]),
            colors.get("warning", base[3]), colors.get("accent", base[4]),
            colors.get("accent-2", base[5]), colors.get("info", base[6]),
            colors.get("text", record["palette"]["text"])]
        theme_file = palette_path.parent / "theme.json"
        if theme_file.is_file():
            pack = _read(theme_file)
            record["fonts"].update({key: value for key, value in pack.get("fonts", {}).items()
                                    if key in ("ui", "document", "mono")})
            record["apps"] = {name: str(theme_id) for name in record["apps"]}
            apps_path = palette_path.parent / "apps.json"
            if apps_path.is_file():
                app_pack = _read(apps_path)
                record["icons"]["theme"] = app_pack.get("icons", {}).get("theme", record["icons"]["theme"])
                cursor_pack = app_pack.get("cursor", {})
                record["cursor"]["theme"] = cursor_pack.get("theme", record["cursor"]["theme"])
                size_names = {"small": 24, "medium": 32, "large": 48}
                record["cursor"]["size"] = size_names.get(cursor_pack.get("size"), record["cursor"]["size"])
            shape = pack.get("shape", {})
            if "radius" in shape:
                record["shape"]["radius"].update({k: v for k, v in shape["radius"].items()
                                                   if k in record["shape"]["radius"]})
            record["shape"]["border_width"] = shape.get("border_width", record["shape"]["border_width"])
    fonts = current.get("fonts", {})
    if isinstance(fonts, Mapping):
        record["fonts"]["ui"] = fonts.get("ui_family") or record["fonts"]["ui"]
        record["fonts"]["mono"] = fonts.get("mono_family") or record["fonts"]["mono"]
        record["icons"]["theme"] = fonts.get("icon_theme") or record["icons"]["theme"]
        record["cursor"]["theme"] = fonts.get("cursor_theme") or record["cursor"]["theme"]
        record["cursor"]["size"] = fonts.get("cursor_size") or record["cursor"]["size"]
    effects = current.get("effects", {})
    if isinstance(effects, Mapping):
        record["effects"]["blur"] = bool(effects.get("blur", record["effects"]["blur"]))
        record["effects"]["shadow_strength"] = 1.0 if effects.get("shadows", True) else 0.0
    glass = current.get("glass", {})
    if isinstance(glass, Mapping):
        for entry in glass.get("per_app_opacity", []):
            if isinstance(entry, Mapping) and isinstance(entry.get("class"), str):
                record["effects"]["opacity"][entry["class"]] = entry.get("opacity", 1.0)
    animation = current.get("animation", {})
    if isinstance(animation, Mapping):
        record["motion"]["personality"] = animation.get("preset", record["motion"]["personality"])
        record["motion"]["speed"] = animation.get("speed", record["motion"]["speed"])
        record["motion"]["reduce"] = animation.get("reduce_motion", record["motion"]["reduce"])
    from .palette import guarded
    record["palette"], record["contrast_adjustments"] = guarded(record["palette"])
    core.validate_look(record)
    return record
