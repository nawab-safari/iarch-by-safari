# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Deterministic contrast correction and text exporters for the shared palette."""
from __future__ import annotations

import json
from typing import Dict, Iterable, Mapping, Tuple

from . import core

TEXT_PAIRS = (("text", "background"), ("text", "surface"),
              ("text-muted", "background"), ("text-muted", "surface"))
MIN_TEXT_RATIO = 4.5


def _rgb(value: str) -> Tuple[float, float, float]:
    if not core.HEX.fullmatch(value):
        raise core.LookError(f"not a six-digit hexadecimal color: {value!r}")
    return tuple(int(value[i:i+2], 16) / 255 for i in (1, 3, 5))


def luminance(value: str) -> float:
    def channel(v: float) -> float:
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = _rgb(value)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(foreground: str, background: str) -> float:
    a, b = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def _hex(rgb: Tuple[float, float, float]) -> str:
    return "#" + "".join(f"{round(max(0, min(1, c)) * 255):02X}" for c in rgb)


def adjust_text(foreground: str, background: str, minimum: float = MIN_TEXT_RATIO) -> Tuple[str, Dict[str, object]]:
    """Move a foreground minimally toward black or white until its ratio passes.

    A 20-step binary search per direction makes the result deterministic; if neither
    endpoint can satisfy a caller-supplied ratio, refuse rather than silently claim success.
    """
    if minimum < 1 or minimum > 21:
        raise core.LookError("contrast minimum must be between 1 and 21")
    original = foreground
    if contrast(original, background) >= minimum:
        return original, {"from": original, "to": original, "ratio": round(contrast(original, background), 4), "adjusted": False}
    source = _rgb(original)
    candidates = []
    for endpoint in ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)):
        low, high = 0.0, 1.0
        for _ in range(20):
            amount = (low + high) / 2
            mixed = tuple(s + (e - s) * amount for s, e in zip(source, endpoint))
            ratio = contrast(_hex(mixed), background)
            if ratio >= minimum:
                high = amount
            else:
                low = amount
        mixed = tuple(s + (e - s) * high for s, e in zip(source, endpoint))
        adjusted = _hex(mixed)
        ratio = contrast(adjusted, background)
        if ratio >= minimum:
            candidates.append((high, adjusted, ratio))
    if not candidates:
        raise core.LookError(f"no foreground adjustment reaches contrast {minimum}:1")
    _, chosen, ratio = min(candidates, key=lambda item: (item[0], item[1]))
    return chosen, {"from": original, "to": chosen, "ratio": round(ratio, 4), "adjusted": True}


def guarded(palette: Mapping[str, object]) -> Tuple[Dict[str, object], Dict[str, Dict[str, object]]]:
    """Return a copied palette with text roles corrected against declared surfaces."""
    colors = {key: value for key, value in palette.items()}
    adjustments: Dict[str, Dict[str, object]] = {}
    for foreground, background in TEXT_PAIRS:
        if foreground not in colors or background not in colors:
            continue
        corrected, audit = adjust_text(str(colors[foreground]), str(colors[background]))
        colors[foreground] = corrected
        adjustments[f"{foreground}_on_{background}"] = audit
    return colors, adjustments


def _required(p: Mapping[str, object]) -> None:
    core.validate_look({"_copyright": "Copyright (C) 2026 Safari — GPL-3.0-or-later",
        "version": 1, "palette": dict(p), "fonts": {}, "shape": {}, "effects": {},
        "icons": {}, "cursor": {}, "motion": {"personality": "smooth", "speed": 1, "reduce": False}, "apps": {}})


def kitty(p: Mapping[str, object]) -> str:
    _required(p)
    lines = [f"background {p['background']}", f"foreground {p['text']}",
             f"cursor {p.get('cursor', p['text'])}", f"selection_background {p['selection']}"]
    ansi = p.get("ansi", [])
    if len(ansi) == 16:
        lines.extend(f"color{i} {c}" for i, c in enumerate(ansi))
    return "\n".join(lines) + "\n"


def fish(p: Mapping[str, object]) -> str:
    _required(p)
    values = {"normal": "text", "command": "accent", "quote": "success", "error": "danger",
              "param": "text-muted", "comment": "outline"}
    return "".join(f"set -g fish_color_{name} {p[role]}\n" for name, role in values.items())


def starship(p: Mapping[str, object]) -> str:
    _required(p)
    return "[palettes.iarch]\n" + "".join(f'{k} = "{p[k]}"\n' for k in
        ("background", "surface", "text", "text-muted", "accent", "accent-2", "success", "warning", "danger", "info"))


def gtk(p: Mapping[str, object]) -> str:
    _required(p)
    names = ("background", "surface", "surface-high", "outline", "text", "text-muted", "accent", "accent-2", "success", "warning", "danger", "info", "selection", "link")
    return "".join(f"@define-color iarch_{name.replace('-', '_')} {p[name]};\n" for name in names if name in p)


def thunar_css_variables(p: Mapping[str, object]) -> str:
    _required(p)
    names = ("background", "surface", "text", "text-muted", "accent", "outline")
    return ":root {\n" + "".join(f"  --iarch-{n}: {p[n]};\n" for n in names) + "}\n"


def bar_tokens(p: Mapping[str, object]) -> str:
    _required(p)
    return "[palette]\n" + "".join(f'{k.replace("-", "_")} = "{p[k]}"\n' for k in
        ("background", "surface", "text", "accent", "accent-2", "success", "warning", "danger"))


def wallpaper_accent(p: Mapping[str, object]) -> str:
    _required(p)
    return json.dumps({"accent": p["accent"], "accent_2": p["accent-2"],
                       "background": p["background"], "text": p["text"]}, sort_keys=True, indent=2) + "\n"


EXPORTERS = {"kitty": kitty, "fish": fish, "starship": starship, "gtk": gtk,
             "thunar-css": thunar_css_variables, "bar": bar_tokens, "wallpaper": wallpaper_accent}
