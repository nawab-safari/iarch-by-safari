# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""The six Dynamic theme packs, written from one table instead of by hand.

Inputs
    ``SPECS`` below: one entry per theme, carrying the palette, the shape scale,
    the surface variants, the motion feel and the wallpaper recipe the reference
    screenshots describe.

Outputs
    ``data/themes/<id>/`` -- the seven pack documents plus one wallpaper recipe.
    ``docs/themes/<id>.md`` -- the 25-item parity checklist with an empty Result
    column, because a checklist filled in before anyone looked at a screen is a
    checklist that lies.

Why a generator
    Six packs are six copies of the same seven-file contract. Written by hand they
    drift: one theme gets eight colours and the next nine, one forgets that
    ``variants`` must match ``layout.json`` exactly, and the validator catches it
    only after the mistake is committed. Here the agreement is structural -- every
    document is built from the same ``spec`` -- and ``--check`` re-derives all of
    them, so a hand edit to one JSON file fails a gate rather than surviving.

What this module does not do
    It renders no pixels and applies nothing. Wallpapers are rendered by
    ``gen_wallpapers.py`` from the recipes; previews are drawn by
    ``theme_pack_preview.py``; applying is ``theme_pack_apply.py``.

Usage
    python3 iarch/cli/dynamic_packs.py            # write every pack and checklist
    python3 iarch/cli/dynamic_packs.py --check    # fail if a committed file differs
    python3 iarch/cli/dynamic_packs.py --print ember
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[2]
THEMES = ROOT / "data" / "themes"
DOCS = ROOT / "docs" / "themes"
COPYRIGHT = "Copyright (C) 2026 Safari — GPL-3.0-or-later"

#: The surface names the shell registers, in the order the pack format lists them.
SURFACES = ("bar", "overview", "sidebar-right", "sidebar-left", "dock", "osk")
#: The fourteen palette roles. The shell's own QML projection carries eight of
#: them (background, surface, text, accent, on-accent, secondary, error, outline);
#: the rest reach Hyprland borders, the terminal, the app styling and the
#: wallpaper recipes, which is why they are in the pack rather than in the shell.
ROLES = ("background", "surface", "surface-high", "outline", "text", "text-muted",
         "accent", "accent-2", "secondary", "success", "warning", "urgent", "error",
         "on-accent")
#: Slots that name a palette role rather than a number, per pack document.
ROLE_SLOTS = ("active_border", "inactive_border", "shadow.color", "gtk.accent",
              "kitty.foreground", "kitty.background", "kitty.cursor",
              "fish.command", "fish.error", "starship.accent")

#: The three sound events a pack carries, in the order the schema lists them.
SOUND_EVENTS = ("notification", "volume", "switch")

#: Radius tierts every pack declares, in the order the schema lists them.
TIERS = ("none", "xs", "sm", "md", "lg", "xl", "pill")

SPECS: Dict[str, dict] = {
    "ember": {
        "name": "Ember",
        "description": "A cozy greenhouse at dusk: orange lamplight over brown stone, "
                       "chamfered corners and a thin accent border.",
        "palette": {"background": "#221C1A", "surface": "#2B2420", "surface-high": "#3E332A",
                    "outline": "#8E7F70", "text": "#F3E3CF", "text-muted": "#C3B09A",
                    "accent": "#F0A24A", "accent-2": "#D98A3D", "secondary": "#C9B49B",
                    "success": "#A9C98A", "warning": "#E9B15E", "urgent": "#E0796B",
                    "error": "#E0695A", "on-accent": "#241705"},
        "fonts": {"ui": "Inter", "display": "Inter Display", "mono": "JetBrainsMono Nerd Font"},
        "radius": {"none": 0, "xs": 4, "sm": 8, "md": 10, "lg": 12, "xl": 16, "pill": 999},
        "components": {"window": "md", "panel": "lg", "card": "sm", "button": "sm",
                       "input": "sm", "tooltip": "xs", "chip": "pill", "osk-key": "sm"},
        "chamfer": 10, "border_width": 1, "border_style": "solid", "surfaceStyle": "solid",
        "sizes": {"small": 4, "medium": 10, "large": 20},
        "surfaces": {"bar": ("hex", "top", "medium", True,
                             ["media", "search", "workspaces", "clock", "gauges", "notifications"]),
                     "overview": ("grid-bordered", "center", "large", True, []),
                     "sidebar-right": ("tiles", "right", "medium", False, []),
                     "sidebar-left": ("media", "left", "medium", False, []),
                     "dock": ("default", "bottom", "large", True, []),
                     "osk": ("default", "bottom", "medium", False, [])},
        "motion": {"fast": 140, "normal": 240, "slow": 420, "easing": "InOutCubic",
                   "styles": {"bar": "fade", "overview": "fade", "sidebar-right": "fade",
                              "sidebar-left": "slide", "dock": "slide", "osk": "fade"}},
        "hypr": {"gaps_in": "small", "gaps_out": "medium", "border_width": "small",
                 "rounding": "md", "blur": (False, "small", 2), "shadow": (True, "medium"),
                 "animations": "smooth", "window_rules": []},
        "visualizer": {"bar_count": 32, "spacing": "small"},
        "wallpaper": {"kind": "gradient", "seed": 20261206, "style": "diagonal",
                      "colors": ["background", "surface", "surface-high"], "size": "large",
                      "grain": 0.22, "vignette": 0.5},
        "credits": ["adw-gtk3", "bibata-cursor", "font-display", "font-ui",
                    "font-mono-vendored", "kitty", "papirus-icon-theme", "starship"],
    },
    "gold-noir": {
        "name": "Gold Noir",
        "description": "Black glass with golden bokeh: floating pills, warm gold hairlines "
                       "and a media panel that stays open until the pointer leaves.",
        "palette": {"background": "#0B0503", "surface": "#1A0C04", "surface-high": "#2E2317",
                    "outline": "#827055", "text": "#F2E6D2", "text-muted": "#BCA684",
                    "accent": "#D2A768", "accent-2": "#F0C75E", "secondary": "#E0C79A",
                    "success": "#8FBF7F", "warning": "#E8B45C", "urgent": "#E0574A",
                    "error": "#D9695A", "on-accent": "#1A0C04"},
        "fonts": {"ui": "Inter", "display": "Inter Display", "mono": "JetBrainsMono Nerd Font"},
        "radius": {"none": 0, "xs": 4, "sm": 8, "md": 12, "lg": 14, "xl": 20, "pill": 999},
        "components": {"window": "lg", "panel": "md", "card": "md", "button": "sm",
                       "input": "sm", "tooltip": "xs", "chip": "pill", "osk-key": "sm"},
        "chamfer": 0, "border_width": 1, "border_style": "solid", "surfaceStyle": "glass",
        "sizes": {"small": 6, "medium": 12, "large": 24},
        "surfaces": {"bar": ("pills", "top", "medium", True, ["media", "workspaces", "clock"]),
                     "overview": ("grid-plain", "center", "large", True, []),
                     "sidebar-right": ("tiles", "right", "medium", False, []),
                     "sidebar-left": ("media", "left", "large", True,
                                      ["media", "today", "timer"]),
                     "dock": ("default", "bottom", "large", False, []),
                     "osk": ("default", "bottom", "medium", False, [])},
        "motion": {"fast": 160, "normal": 280, "slow": 480, "easing": "OutCubic",
                   "styles": {"bar": "fade", "overview": "scale", "sidebar-right": "slide",
                              "sidebar-left": "slide", "dock": "fade", "osk": "fade"}},
        "hypr": {"gaps_in": "small", "gaps_out": "medium", "border_width": "small",
                 "rounding": "md", "blur": (True, "medium", 3), "shadow": (True, "large"),
                 "animations": "smooth",
                 "window_rules": [{"class": "pavucontrol", "effect": "float", "enabled": True}]},
        "visualizer": None,
        "wallpaper": {"kind": "mesh", "seed": 20261213, "style": "mesh",
                      "colors": ["background", "surface", "surface-high"], "size": "large",
                      "grain": 0.28, "vignette": 0.5},
        "credits": ["adw-gtk3", "bibata-cursor", "font-display", "font-ui",
                    "font-mono-vendored", "kitty", "papirus-icon-theme", "starship"],
    },
    "violet-dusk": {
        "name": "Violet Dusk",
        "description": "A rainy purple night: lilac highlights on dark plum, glowing edges "
                       "and a salmon card when something is urgent.",
        "palette": {"background": "#1A151C", "surface": "#251624", "surface-high": "#3D2B45",
                    "outline": "#8B7993", "text": "#EDE3F2", "text-muted": "#C0AECB",
                    "accent": "#CBB1F2", "accent-2": "#8F6C89", "secondary": "#A78FB8",
                    "success": "#9FD5AE", "warning": "#F4C98F", "urgent": "#F4A9A0",
                    "error": "#F0837B", "on-accent": "#211430"},
        "fonts": {"ui": "Noto Sans", "display": "Inter Display",
                  "mono": "JetBrainsMono Nerd Font"},
        "radius": {"none": 0, "xs": 4, "sm": 10, "md": 14, "lg": 16, "xl": 24, "pill": 999},
        "components": {"window": "lg", "panel": "md", "card": "md", "button": "sm",
                       "input": "sm", "tooltip": "xs", "chip": "pill", "osk-key": "sm"},
        "chamfer": 0, "border_width": 1, "border_style": "solid", "surfaceStyle": "glass",
        "sizes": {"small": 4, "medium": 12, "large": 24},
        "surfaces": {"bar": ("center", "top", "medium", True,
                             ["media", "workspaces", "clock", "battery", "wifi"]),
                     "overview": ("grid-plain", "center", "large", True, []),
                     "sidebar-right": ("tiles", "right", "large", True,
                                       ["battery", "network", "audio", "system"]),
                     "sidebar-left": ("day", "left", "medium", False, []),
                     "dock": ("default", "bottom", "large", False, []),
                     "osk": ("default", "bottom", "medium", False, [])},
        "motion": {"fast": 120, "normal": 220, "slow": 380, "easing": "InOutCubic",
                   "styles": {"bar": "fade", "overview": "scale", "sidebar-right": "slide",
                              "sidebar-left": "slide", "dock": "fade", "osk": "fade"}},
        "hypr": {"gaps_in": "small", "gaps_out": "medium", "border_width": "small",
                 "rounding": "md", "blur": (True, "medium", 3), "shadow": (True, "medium"),
                 "animations": "snappy", "window_rules": []},
        "visualizer": None,
        "wallpaper": {"kind": "radial", "seed": 20261214, "style": "radial",
                      "colors": ["background", "surface", "surface-high"], "size": "large",
                      "grain": 0.28, "vignette": 0.5},
        "credits": ["adw-gtk3", "bibata-cursor", "font-display", "font-ui",
                    "font-mono-vendored", "kitty", "papirus-icon-theme", "starship"],
    },
    "forest-mist": {
        "name": "Forest Mist",
        "description": "Misty pine forest: mint green on charcoal, a wide statistics bar, "
                       "plain grid overview and quiet, short motion.",
        "palette": {"background": "#131412", "surface": "#1B1C1A", "surface-high": "#2D2E2C",
                    "outline": "#767C74", "text": "#E4E8DE", "text-muted": "#B2B8AB",
                    "accent": "#B5EBA0", "accent-2": "#51574C", "secondary": "#8FA184",
                    "success": "#B5EBA0", "warning": "#E4C07A", "urgent": "#D9765F",
                    "error": "#E2907F", "on-accent": "#14200F"},
        "fonts": {"ui": "Inter", "display": "Inter Display", "mono": "DejaVu Sans"},
        "radius": {"none": 0, "xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 20, "pill": 999},
        "components": {"window": "md", "panel": "lg", "card": "md", "button": "sm",
                       "input": "sm", "tooltip": "xs", "chip": "pill", "osk-key": "sm"},
        "chamfer": 0, "border_width": 1, "border_style": "solid", "surfaceStyle": "solid",
        "sizes": {"small": 4, "medium": 12, "large": 20},
        "surfaces": {"bar": ("wide-stats", "top", "medium", True,
                             ["window-title", "media", "workspaces", "clock", "gauges",
                              "capture", "battery"]),
                     "overview": ("grid-plain", "center", "large", True, []),
                     "sidebar-right": ("circles", "right", "medium", False, []),
                     "sidebar-left": ("day", "left", "medium", False, []),
                     "dock": ("default", "bottom", "large", False, []),
                     "osk": ("default", "bottom", "medium", False, [])},
        "motion": {"fast": 120, "normal": 200, "slow": 340, "easing": "OutCubic",
                   "styles": {"bar": "fade", "overview": "fade", "sidebar-right": "slide",
                              "sidebar-left": "slide", "dock": "fade", "osk": "fade"}},
        "hypr": {"gaps_in": "small", "gaps_out": "medium", "border_width": "small",
                 "rounding": "md", "blur": (True, "medium", 2), "shadow": (False, "medium"),
                 "animations": "minimal", "window_rules": []},
        "visualizer": {"bar_count": 24, "spacing": "medium"},
        "wallpaper": {"kind": "mesh", "seed": 20261213, "style": "mesh",
                      "colors": ["background", "surface", "surface-high"], "size": "large",
                      "grain": 0.28, "vignette": 0.45},
        "credits": ["adw-gtk3", "bibata-cursor", "dejavu-fonts", "font-display", "font-ui",
                    "kitty", "papirus-icon-theme", "starship"],
    },
    "mauve-eclipse": {
        "name": "Mauve Eclipse",
        "description": "A calm dark mauve swoosh: pink highlights on near-black glass, a wide "
                       "bar with a notification bell, and an assistant panel on the left.",
        "palette": {"background": "#0A0B0E", "surface": "#19131C", "surface-high": "#332B37",
                    "outline": "#847686", "text": "#EFE6F1", "text-muted": "#B8AABE",
                    "accent": "#F0B8E8", "accent-2": "#55495A", "secondary": "#B79BC0",
                    "success": "#9FD3A8", "warning": "#EFC98C", "urgent": "#E77F96",
                    "error": "#EE8C8C", "on-accent": "#241326"},
        "fonts": {"ui": "Inter", "display": "Inter Display", "mono": "JetBrainsMono Nerd Font"},
        "radius": {"none": 0, "xs": 4, "sm": 8, "md": 12, "lg": 14, "xl": 22, "pill": 999},
        "components": {"window": "lg", "panel": "md", "card": "md", "button": "sm",
                       "input": "sm", "tooltip": "xs", "chip": "pill", "osk-key": "sm"},
        "chamfer": 0, "border_width": 1, "border_style": "solid", "surfaceStyle": "glass",
        "sizes": {"small": 6, "medium": 14, "large": 26},
        "surfaces": {"bar": ("wide-bell", "top", "medium", True,
                             ["window-title", "media", "workspaces", "clock", "gauges",
                              "capture", "keyboard", "battery", "notifications"]),
                     "overview": ("grid-plain", "center", "large", True, []),
                     "sidebar-right": ("circles", "right", "medium", False, []),
                     "sidebar-left": ("assistant", "left", "large", True,
                                      ["today", "tasks", "timer"]),
                     "dock": ("default", "bottom", "large", False, []),
                     "osk": ("default", "bottom", "medium", False, [])},
        "motion": {"fast": 150, "normal": 260, "slow": 420, "easing": "InOutQuad",
                   "styles": {"bar": "fade", "overview": "scale", "sidebar-right": "slide",
                              "sidebar-left": "slide", "dock": "fade", "osk": "slide"}},
        "hypr": {"gaps_in": "small", "gaps_out": "medium", "border_width": "small",
                 "rounding": "md", "blur": (True, "medium", 3), "shadow": (True, "large"),
                 "animations": "smooth", "window_rules": []},
        "visualizer": None,
        "wallpaper": {"kind": "gradient", "seed": 20261215, "style": "diagonal",
                      "colors": ["background", "surface", "surface-high"], "size": "large",
                      "grain": 0.28, "vignette": 0.5},
        "credits": ["adw-gtk3", "bibata-cursor", "font-display", "font-ui",
                    "font-mono-vendored", "kitty", "papirus-icon-theme", "starship"],
    },
    "crimson-flow": {
        "name": "Crimson Flow",
        "description": "Red fractal flow: coral and amber over deep red, a tabbed right "
                       "sidebar and a warmer tint behind any urgent notification.",
        "palette": {"background": "#1E100E", "surface": "#2B1A18", "surface-high": "#3B2623",
                    "outline": "#8F716D", "text": "#F4E6E2", "text-muted": "#C6AFA9",
                    "accent": "#F28B82", "accent-2": "#E9A23B", "secondary": "#D8B49F",
                    "success": "#9CC98C", "warning": "#E9A23B", "urgent": "#E9A23B",
                    "error": "#E2604F", "on-accent": "#2A0F0B"},
        "fonts": {"ui": "Noto Sans", "display": "Inter Display",
                  "mono": "JetBrainsMono Nerd Font"},
        "radius": {"none": 0, "xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 22, "pill": 999},
        "components": {"window": "md", "panel": "lg", "card": "md", "button": "sm",
                       "input": "sm", "tooltip": "xs", "chip": "pill", "osk-key": "sm"},
        "chamfer": 0, "border_width": 1, "border_style": "solid", "surfaceStyle": "solid",
        "sizes": {"small": 4, "medium": 12, "large": 22},
        "surfaces": {"bar": ("wide-bell", "top", "medium", True,
                             ["window-title", "media", "workspaces", "clock", "gauges",
                              "capture", "keyboard", "wifi", "battery", "notifications"]),
                     "overview": ("grid-plain", "center", "large", True, []),
                     "sidebar-right": ("tab-strip", "right", "large", True,
                                       ["audio", "bluetooth", "network", "media"]),
                     "sidebar-left": ("day", "left", "medium", False, []),
                     "dock": ("default", "bottom", "large", False, []),
                     "osk": ("default", "bottom", "medium", False, [])},
        "motion": {"fast": 130, "normal": 240, "slow": 400, "easing": "InOutCubic",
                   "styles": {"bar": "fade", "overview": "fade", "sidebar-right": "slide",
                              "sidebar-left": "slide", "dock": "fade", "osk": "slide"}},
        "hypr": {"gaps_in": "small", "gaps_out": "medium", "border_width": "small",
                 "rounding": "md", "blur": (True, "small", 2), "shadow": (True, "medium"),
                 "animations": "snappy", "window_rules": []},
        "visualizer": {"bar_count": 28, "spacing": "small"},
        "wallpaper": {"kind": "mesh", "seed": 20261216, "style": "aurora",
                      "colors": ["background", "surface", "surface-high"], "size": "large",
                      "grain": 0.26, "vignette": 0.5},
        "credits": ["adw-gtk3", "bibata-cursor", "font-display", "font-ui",
                    "font-mono-vendored", "kitty", "papirus-icon-theme", "starship"],
    },
}

#: The 25 parity checks every theme carries. Part 5 asks for a checklist per theme
#: with a Result column, because a theme is "done" only once someone has compared
#: it against its screenshot on a running session.
PARITY = (
    "Bar variant matches the screenshot's silhouette",
    "Bar blocks sit in the described order",
    "Workspace indicator style matches (dots, bubbles or pills)",
    "Clock format and placement match",
    "Gauges are rings, bars or numbers as described",
    "Battery shows a ring or a bar where the screenshot does",
    "Capture and picker buttons are present where described",
    "Overview variant (grid-plain or grid-bordered) matches",
    "Overview outer border and title bar match",
    "Overview tiles are 5 by 2 with proportional windows",
    "Search pill fill and shape match",
    "Launcher matches the theme's surface treatment",
    "Right sidebar variant matches (tiles, circles or tab strip)",
    "Active toggle colour is the theme's accent",
    "Urgent notification uses the theme's urgent role",
    "Calendar and to-do layout matches (side by side or tabs)",
    "Left sidebar variant matches (media, assistant or day)",
    "Media dock and spectrum mood match",
    "Notification toast style matches (slide or scale, corner)",
    "Fonts render as the described family and weight",
    "Window borders, radius and gaps match",
    "Wallpaper mood matches the described recipe",
    "Motion feels as described (gentle, snappy or calm)",
    "Terminal colours and prompt shapes match",
    "Sound feel matches the theme's mood",
)


def _manifest(pack_id: str, spec: dict) -> dict:
    return {
        "_copyright": COPYRIGHT,
        "schema_version": 1,
        "id": pack_id,
        "name": spec["name"],
        "description": spec["description"],
        "engine": "ishell",
        "mode": "dark",
        "fonts": dict(spec["fonts"]),
        "shape": {"radius": dict(spec["radius"]), "components": dict(spec["components"]),
                  "chamfer": spec["chamfer"], "border_width": spec["border_width"],
                  "border_style": spec["border_style"]},
        "surfaceStyle": spec["surfaceStyle"],
        "accentStrategy": "fixed",
        **({"visualizer": dict(spec["visualizer"])} if spec["visualizer"] else {}),
        "variants": [f"{name}:{value[0]}" for name, value in spec["surfaces"].items()],
        "capabilities": {"packages": ["quickshell"], "hyprland": ["animations"]},
        "credits": list(spec["credits"]),
    }


def _layout(pack_id: str, spec: dict) -> dict:
    return {
        "_copyright": COPYRIGHT, "schema_version": 1, "id": pack_id,
        "sizes": dict(spec["sizes"]),
        "surfaces": {name: {"enabled": value[3], "variant": value[0], "position": value[1],
                            "size": value[2], "order": list(value[4])}
                     for name, value in spec["surfaces"].items()},
    }


def _hypr(pack_id: str, spec: dict) -> dict:
    hypr = spec["hypr"]
    blur, blur_size, passes = hypr["blur"]
    shadow_enabled, shadow_range = hypr["shadow"]
    return {
        "_copyright": COPYRIGHT, "schema_version": 1, "id": pack_id,
        "gaps_in": hypr["gaps_in"], "gaps_out": hypr["gaps_out"],
        "border_width": hypr["border_width"], "rounding": hypr["rounding"],
        "active_border": "accent", "inactive_border": "outline",
        "blur": {"enabled": blur, "size": blur_size, "passes": passes},
        "shadow": {"enabled": shadow_enabled, "range": shadow_range, "color": "background"},
        "window_rules": [dict(rule) for rule in hypr["window_rules"]],
        "animations": {"enabled": True, "preset": hypr["animations"]},
        # One entry per namespace the shell creates; the effects are the vocabulary
        # data/design/tokens.json records, so a pack cannot ask for one nobody has
        # read out of Hyprland.
        "layer_rules": [
            {"namespace": "ishell-bar", "effects": {"blur": blur, "ignore_alpha": 0.02,
                                                   "xray": True}},
            {"namespace": "ishell-overview", "effects": {"blur": blur, "dim_around": True,
                                                         "ignore_alpha": 0.05}},
            {"namespace": "ishell-sidebar-right", "effects": {"blur": blur,
                                                              "ignore_alpha": 0.05}},
            {"namespace": "ishell-sidebar-left", "effects": {"blur": blur,
                                                             "ignore_alpha": 0.05}},
            {"namespace": "ishell-dock", "effects": {"blur": blur, "ignore_alpha": 0.02,
                                                     "xray": True}},
            {"namespace": "ishell-osk", "effects": {"blur": False, "no_screen_share": True}},
        ],
    }


def documents(pack_id: str, spec: dict = None) -> Dict[str, dict]:
    """Every JSON document of one pack, keyed by the path below the pack root."""
    spec = SPECS[pack_id] if spec is None else spec
    recipe = spec["wallpaper"]
    # The recipe is written beside the documents it is built from, not re-derived
    # here: a generator that re-composes the same JSON twice is two answers to one
    # question, and the schema would have to accept both.
    return {
        "theme.json": _manifest(pack_id, spec),
        "palette.json": {"_copyright": COPYRIGHT, "schema_version": 1, "id": pack_id,
                         "mode": "dark", "colors": dict(spec["palette"])},
        "layout.json": _layout(pack_id, spec),
        "motion.json": {
            "_copyright": COPYRIGHT, "schema_version": 1, "id": pack_id,
            "durations": {key: spec["motion"][key] for key in ("fast", "normal", "slow")},
            "transition": "fade", "easing": spec["motion"]["easing"],
            "surfaces": {name: {"duration": "normal", "style": spec["motion"]["styles"][name]}
                         for name in SURFACES},
        },
        "sounds.json": {
            "_copyright": COPYRIGHT, "schema_version": 1, "id": pack_id,
            # The three events every pack carries, each naming the WAV that
            # `iarch/cli/gen_sounds.py` synthesises from this theme's voice. The
            # validator refuses an enabled event whose file is missing, and this
            # generator and that one read the same six ids, so they cannot disagree.
            "events": {event: {"file": f"sounds/{event}.wav", "volume": 0.32,
                               "enabled": True}
                       for event in SOUND_EVENTS},
        },
        "hypr.json": _hypr(pack_id, spec),
        "apps.json": {
            "_copyright": COPYRIGHT, "schema_version": 1, "id": pack_id,
            "gtk": {"theme": "adw-gtk3-dark", "accent": "accent"},
            "qt": {"theme": "adwaita-dark"},
            "kitty": {"foreground": "text", "background": "background",
                      "cursor": "accent", "font": "mono",
                      **json.loads((ROOT / "data/design/kitty-presets.json").read_text(encoding="utf-8"))["presets"][pack_id]},
            "fish": {"command": "accent", "error": "error"},
            "starship": {"accent": "accent"},
            "cursor": {"theme": "Bibata-Modern-Classic", "size": "large"},
            "icons": {"theme": "Papirus-Dark"},
            "fonts": {"ui": "ui", "display": "display", "mono": "mono"},
        },
        f"wallpapers/{recipe['style']}.json": {
            "_copyright": COPYRIGHT, "schema_version": 1, "id": pack_id,
            "kind": recipe["kind"], "style": recipe["style"], "seed": recipe["seed"],
            "colors": list(recipe["colors"]), "size": recipe["size"],
            "grain": recipe["grain"], "vignette": recipe["vignette"],
        },
    }


def parity_markdown(pack_id: str, spec: dict) -> str:
    """The per-theme parity checklist, with an empty Result column on purpose."""
    lines = [f"# {spec['name']} (`{pack_id}`)", "",
             "<!-- Generated by iarch/cli/dynamic_packs.py; do not edit. -->", "",
             spec["description"], "",
             "A theme counts as done only when every row below has been compared against its",
             "reference screenshot **on a running session**. Nothing in this repository has",
             "been, so every row says so, and `docs/UNVERIFIED.md` THEM-01 says it once for all",
             "six.", "",
             "| # | Check | Result |", "| --- | --- | --- |"]
    lines += [f"| {number} | {item} | not yet compared |"
              for number, item in enumerate(PARITY, start=1)]
    lines += ["", "## Pack facts", "",
              f"- Bar: `{spec['surfaces']['bar'][0]}`, overview: "
              f"`{spec['surfaces']['overview'][0]}`, right sidebar: "
              f"`{spec['surfaces']['sidebar-right'][0]}`, left sidebar: "
              f"`{spec['surfaces']['sidebar-left'][0]}`",
              f"- Surface fill: `{spec['surfaceStyle']}`, accent `{spec['palette']['accent']}`, "
              f"urgent `{spec['palette']['urgent']}`",
              f"- Fonts: {spec['fonts']['ui']} / {spec['fonts']['display']} / "
              f"{spec['fonts']['mono']}",
              "- Sounds: `sounds/notification.wav`, `volume.wav` and `switch.wav`, "
              "synthesised by `iarch/cli/gen_sounds.py`, volume 0.32",
              f"- Wallpaper: `{spec['wallpaper']['style']}` recipe, seed "
              f"{spec['wallpaper']['seed']}, roles "
              + ", ".join(f"`{role}`" for role in spec["wallpaper"]["colors"]),
              "", "Copyright (C) 2026 Safari — GPL-3.0-or-later", ""]
    return "\n".join(lines)


def render(pack_id: str = None) -> Dict[Path, str]:
    """Every generated file, keyed by its absolute path. Nothing is written."""
    result: Dict[Path, str] = {}
    for key, spec in SPECS.items():
        if pack_id and key != pack_id:
            continue
        for name, doc in documents(key, spec).items():
            result[THEMES / key / name] = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
        result[DOCS / f"{key}.md"] = parity_markdown(key, spec)
    return result


def diff(pack_id: str = None) -> List[str]:
    """Paths whose committed bytes differ from a fresh render, plus missing ones."""
    problems = []
    for path, text in render(pack_id).items():
        try:
            actual = path.read_text(encoding="utf-8")
        except OSError:
            problems.append(f"missing: {path.relative_to(ROOT).as_posix()}")
            continue
        if actual != text:
            problems.append(f"stale: {path.relative_to(ROOT).as_posix()}")
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="fail when a committed pack differs from a fresh render")
    parser.add_argument("--print", dest="show", metavar="ID",
                        help="print one pack's documents instead of writing them")
    parser.add_argument("--only", metavar="ID", help="write or check a single pack")
    args = parser.parse_args(argv)
    if args.only and args.only not in SPECS:
        print(f"dynamic-packs: unknown pack {args.only!r}", file=sys.stderr)
        return 2
    if args.show:
        if args.show not in SPECS:
            print(f"dynamic-packs: unknown pack {args.show!r}", file=sys.stderr)
            return 2
        print(json.dumps({name: doc for name, doc in documents(args.show).items()}, indent=2))
        return 0
    if args.check:
        problems = diff(args.only)
        for problem in problems:
            print(f"dynamic-packs: {problem}", file=sys.stderr)
        if problems:
            print(f"dynamic-packs: {len(problems)} file(s) differ from a fresh render",
                  file=sys.stderr)
            return 1
        print("dynamic-packs: every pack and checklist matches a fresh render")
        return 0
    written = 0
    for path, text in render(args.only).items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        written += 1
    print(f"dynamic-packs: {written} file(s) written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
