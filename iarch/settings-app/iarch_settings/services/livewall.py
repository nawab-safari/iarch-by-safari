# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Settings-facing adapter for the help-gated live wallpaper client."""
from __future__ import annotations
from pathlib import Path
from typing import List, Tuple
from iarch.cli import livewall, wallpaper_library

def library_choices():
    return [(item["id"], Path(item["path"]).name) for item in wallpaper_library.list_images()]

def slideshow_choices():
    root = Path.home() / ".config/iarch/wallpaper-slideshows"
    if not root.is_dir(): return []
    return [(path.stem, path.stem) for path in sorted(root.glob("*.json")) if path.is_file() and not path.is_symlink()]

def schedule_choices():
    root = Path.home() / ".config/iarch/wallpaper-schedules"
    if not root.is_dir(): return []
    return [(path.stem, path.stem) for path in sorted(root.glob("*.json")) if path.is_file() and not path.is_symlink()]

def enable_slideshow(name: str) -> str:
    from iarch.cli import wallpaper_scheduler
    try: return wallpaper_scheduler.enable_slideshow(str(name))
    except (wallpaper_scheduler.SchedulerError, OSError, RuntimeError, ValueError) as exc: return f"Slideshow was not enabled: {exc}"

def enable_schedule(name: str) -> str:
    from iarch.cli import wallpaper_scheduler
    try: return wallpaper_scheduler.enable(str(name))
    except (wallpaper_scheduler.SchedulerError, OSError, RuntimeError) as exc: return f"Schedule was not enabled: {exc}"

def disable_schedule() -> str:
    from iarch.cli import wallpaper_scheduler
    try: return wallpaper_scheduler.disable()
    except (OSError, RuntimeError) as exc: return f"Schedule disable failed: {exc}"

def apply_schedule(name: str) -> str:
    try: return livewall.apply_schedule(str(name))
    except (livewall.LivewallError, wallpaper_library.WallpaperError, OSError) as exc:
        return f"Scheduled wallpaper was not applied: {exc}"

def optimize_library_image(image_id: str) -> str:
    try:
        result = wallpaper_library.optimize_image(str(image_id), "balanced")
        return f"Created {result['width']}×{result['height']} WebP derivative ({result['bytes']} bytes)."
    except (wallpaper_library.WallpaperError, OSError) as exc:
        return f"Optimization refused: {exc}"

def status() -> str:
    result=livewall.capabilities()
    if not result["available"]: return "Unavailable: " + result["reason"]
    return "Ready; supported transitions: " + ", ".join(result["transitions"])

def image_choices() -> List[Tuple[str,str]]:
    return [(item["id"], Path(item["path"]).name) for item in wallpaper_library.list_images()]

def apply_image(image_id: str) -> str:
    try: return livewall.apply(str(image_id))
    except (livewall.LivewallError, OSError) as exc: return f"Live wallpaper was not changed: {exc}"

def restore() -> str:
    try: return livewall.restore()
    except (livewall.LivewallError, OSError) as exc: return f"Wallpaper restore refused: {exc}"
