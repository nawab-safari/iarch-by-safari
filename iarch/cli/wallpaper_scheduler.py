# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Opt-in, user-scoped wallpaper schedule runner; no daemon ownership or forced stop."""
from __future__ import annotations
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Optional, Sequence
from iarch.cli import livewall, wallpaper_library

STATE = Path.home() / ".config/iarch/wallpaper-scheduler.json"
UNIT = Path.home() / ".config/systemd/user/iarch-wallpaper-scheduler.service"
TIMER = Path.home() / ".config/systemd/user/iarch-wallpaper-scheduler.timer"

class SchedulerError(ValueError): pass

def enable(name: str) -> str:
    schedule = wallpaper_library.schedule_file(name)
    if not schedule.is_file() or schedule.is_symlink():
        raise SchedulerError("schedule must be an existing regular file")
    # Validate all references before leaving an enabled user unit behind.
    wallpaper_library.scheduled_image(schedule)
    _write_state({"version": 1, "mode": "schedule", "schedule": name})
    _install_units()
    return "Schedule enabled; disable it with iarch-wallpaper-scheduler disable."

def enable_slideshow(name: str) -> str:
    if not wallpaper_library.OUTPUT.fullmatch(name): raise SchedulerError("invalid slideshow name")
    root = Path.home() / ".config/iarch/wallpaper-slideshows"
    path = root / f"{name}.json"
    if not path.is_file() or path.is_symlink():
        raise SchedulerError("slideshow must be an existing regular file")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("version") != 1 or not isinstance(data.get("images"), list) or not data["images"]:
        raise SchedulerError("slideshow record is invalid")
    available = {row["id"] for row in wallpaper_library.list_images()}
    if any(image not in available for image in data["images"]):
        raise SchedulerError("slideshow contains an image outside the verified library")
    interval = data.get("interval_seconds")
    if type(interval) is not int or not wallpaper_library.MIN_INTERVAL <= interval <= wallpaper_library.MAX_INTERVAL:
        raise SchedulerError("slideshow interval is outside supported bounds")
    _write_state({"version": 1, "mode": "slideshow", "name": name,
                  "index": -1, "last_applied": 0})
    _install_units()
    return "Slideshow enabled; disable it with iarch-wallpaper-scheduler disable."

def _write_state(data: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    temporary = STATE.with_name(STATE.name + ".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, STATE)

def _install_units() -> None:
    UNIT.parent.mkdir(parents=True, exist_ok=True)
    python = sys.executable
    service_text = ("[Unit]\nDescription=Apply the selected iarch wallpaper schedule\n\n"
        "[Service]\nType=oneshot\nExecStart=" + python + " -m iarch.cli.wallpaper_scheduler apply\n")
    timer_text = ("[Unit]\nDescription=Check the iarch wallpaper schedule\n\n"
        "[Timer]\nOnStartupSec=30s\nOnUnitActiveSec=60s\nAccuracySec=30s\nPersistent=true\n"
        "\n[Install]\nWantedBy=timers.target\n")
    for path, expected in ((UNIT, service_text), (TIMER, timer_text)):
        if path.is_symlink(): raise SchedulerError("refusing to replace a symlinked user unit")
        if path.exists() and path.read_text(encoding="utf-8") != expected:
            raise SchedulerError(f"refusing to replace an existing unowned unit: {path.name}")
    UNIT.write_text(service_text, encoding="utf-8")
    TIMER.write_text(timer_text, encoding="utf-8")
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True, timeout=15)
    subprocess.run(["systemctl", "--user", "enable", "--now", TIMER.name], check=True, timeout=15)

def disable() -> str:
    # Never stop or disable a unit unless our state marker and generated unit contents match.
    if not STATE.is_file() or STATE.is_symlink(): return "No iarch wallpaper schedule is enabled."
    owned = (UNIT.is_file() and not UNIT.is_symlink()
             and "iarch.cli.wallpaper_scheduler apply" in UNIT.read_text(encoding="utf-8")
             and TIMER.is_file() and not TIMER.is_symlink()
             and "iarch wallpaper schedule" in TIMER.read_text(encoding="utf-8").lower())
    if not owned:
        raise SchedulerError("refusing to remove a changed or unowned user timer")
    subprocess.run(["systemctl", "--user", "disable", "--now", TIMER.name], check=False, timeout=15)
    for unit in (TIMER, UNIT): unit.unlink()
    STATE.unlink()
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False, timeout=15)
    return "iarch wallpaper scheduling disabled; no wallpaper daemon was stopped."

def apply_current(*, now: Optional[float] = None) -> str:
    data = json.loads(STATE.read_text(encoding="utf-8"))
    if data.get("version") != 1: raise SchedulerError("scheduler state is invalid")
    if data.get("mode", "schedule") == "schedule":
        return livewall.apply_schedule(data["schedule"])
    if data.get("mode") != "slideshow": raise SchedulerError("scheduler mode is invalid")
    name = data.get("name")
    if not isinstance(name, str) or not wallpaper_library.OUTPUT.fullmatch(name):
        raise SchedulerError("slideshow name in scheduler state is invalid")
    path = Path.home() / ".config/iarch/wallpaper-slideshows" / f"{name}.json"
    if path.is_symlink() or not path.is_file(): raise SchedulerError("slideshow is missing")
    slide = json.loads(path.read_text(encoding="utf-8"))
    interval = slide.get("interval_seconds")
    images = slide.get("images")
    if (type(interval) is not int or not wallpaper_library.MIN_INTERVAL <= interval <= wallpaper_library.MAX_INTERVAL
            or not isinstance(images, list) or not images or len(images) > wallpaper_library.MAX_SLIDES):
        raise SchedulerError("slideshow record is invalid")
    tick = __import__("time").time() if now is None else now
    last = float(data.get("last_applied", 0))
    if last and tick - last < interval:
        return "Slideshow interval has not elapsed; wallpaper unchanged."
    index = (int(data.get("index", -1)) + 1) % len(images)
    result = livewall.apply(images[index])
    data.update(index=index, last_applied=tick)
    _write_state(data)
    return result

def main(argv: Optional[Sequence[str]] = None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command", required=True)
    use=sub.add_parser("enable"); use.add_argument("schedule")
    slideshow=sub.add_parser("enable-slideshow"); slideshow.add_argument("name")
    sub.add_parser("disable"); sub.add_parser("apply")
    args=parser.parse_args(argv)
    try:
        if args.command=="enable": print(enable(args.schedule))
        elif args.command=="enable-slideshow": print(enable_slideshow(args.name))
        elif args.command=="disable": print(disable())
        else: print(apply_current())
    except (SchedulerError, wallpaper_library.WallpaperError, livewall.LivewallError,
            OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"iarch-wallpaper-scheduler: {exc}\n")
    return 0
if __name__ == "__main__": raise SystemExit(main())
