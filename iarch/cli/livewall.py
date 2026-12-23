# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Capability-gated awww client. No install, shell, guessed daemon start or forced stop."""
from __future__ import annotations
import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Sequence, Tuple
from iarch.cli import live_assets, wallpaper_library

OUTPUT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
TRANSITIONS = {"simple", "fade", "wipe", "grow", "center", "outer", "random"}

class LivewallError(ValueError): pass

def _run(argv: Sequence[str], timeout: float = 8.0):
    return subprocess.run(list(argv), capture_output=True, text=True, timeout=timeout,
                          check=False, shell=False)

def capabilities(run: Callable[[Sequence[str]], Any] = _run, binary: str = "awww") -> Dict[str, Any]:
    """Read installed help before constructing any mutation command."""
    executable = shutil.which(binary)
    if not executable:
        return {"available": False, "reason": f"{binary} is not installed"}
    root = run((executable, "--help"))
    img = run((executable, "img", "--help"))
    query = run((executable, "query", "--help"))
    restore = run((executable, "restore", "--help"))
    if any(result.returncode for result in (root, img, query)):
        return {"available": False, "reason": "installed wallpaper client did not provide required help"}
    root_help = root.stdout + root.stderr
    img_help = img.stdout + img.stderr
    query_help = query.stdout + query.stderr
    restore_help = restore.stdout + restore.stderr
    output_flag = next((flag for flag in ("--outputs", "--output", "-o") if flag in img_help), None)
    if "img" not in root_help or not output_flag or "--transition-type" not in img_help:
        return {"available": False, "reason": "installed client help lacks verified image/output/transition options"}
    if "query" not in root_help or "query" not in query_help:
        return {"available": False, "reason": "installed client help does not verify query capability"}
    restore_ok = "restore" in root_help and restore.returncode == 0
    transitions = sorted(name for name in TRANSITIONS if re.search(rf"\b{re.escape(name)}\b", img_help))
    if "simple" not in transitions:
        return {"available": False, "reason": "installed client help does not verify the simple transition"}
    return {"available": True, "binary": executable, "output_flag": output_flag,
            "restore": restore_ok, "query_json": "--json" in query_help,
            "transitions": transitions}

def _library_image(image_id: str, home: Optional[Path] = None) -> Path:
    for item in wallpaper_library.list_images(home):
        if item["id"] == image_id:
            path = Path(item["path"])
            if path.is_file() and not path.is_symlink(): return path
    raise LivewallError("image id is not in the verified local library")

def apply(image_id: str, output: str = "all", transition: str = "simple", *,
          home: Optional[Path] = None, run: Callable[[Sequence[str]], Any] = _run,
          binary: str = "awww") -> str:
    if output != "all" and not OUTPUT.fullmatch(output): raise LivewallError("invalid output name")
    caps = capabilities(run, binary)
    if not caps["available"]: raise LivewallError(caps["reason"])
    if transition not in caps["transitions"]: raise LivewallError("transition is not supported by the installed client")
    image = _library_image(image_id, home)
    target = caps["binary"]
    query = run((target, "query"))
    if query.returncode:
        raise LivewallError("wallpaper daemon is not responsive; no wallpaper was changed")
    output_args = (caps["output_flag"], output) if output != "all" else ()
    result = run((target, "img", *output_args, "--transition-type", transition, str(image)))
    if result.returncode:
        raise LivewallError((result.stderr or "wallpaper client refused the image").strip())
    return f"Wallpaper sent to {output}; transition {transition}."

def restore(output: str = "all", *, run: Callable[[Sequence[str]], Any] = _run,
            binary: str = "awww") -> str:
    if output != "all" and not OUTPUT.fullmatch(output): raise LivewallError("invalid output name")
    caps = capabilities(run, binary)
    if not caps["available"]: raise LivewallError(caps["reason"])
    if not caps.get("restore"):
        raise LivewallError("installed client help does not verify a restore command")
    target = caps["binary"]
    query = run((target, "query"))
    if query.returncode: raise LivewallError("wallpaper daemon is not responsive")
    args = (target, "restore") + ((caps["output_flag"], output) if output != "all" else ())
    result = run(args)
    if result.returncode: raise LivewallError((result.stderr or "restore failed").strip())
    return f"Restored the daemon's cached wallpaper for {output}."

def apply_schedule(name: str, *, home: Optional[Path] = None,
                   run: Callable[[Sequence[str]], Any] = _run,
                   binary: str = "awww") -> str:
    """Resolve a named local-time schedule and apply it through the guarded client."""
    schedule = wallpaper_library.schedule_file(name, home)
    if not schedule.is_file() or schedule.is_symlink():
        raise LivewallError("schedule is missing or is not a regular file")
    image_id = wallpaper_library.scheduled_image(schedule, home=home)
    result = apply(image_id, home=home, run=run, binary=binary)
    return f"Schedule {name!r} selected {image_id}: {result}"

def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="inspect installed awww help; make no changes")
    use = sub.add_parser("apply"); use.add_argument("image_id"); use.add_argument("--output", default="all"); use.add_argument("--transition", default="simple", choices=sorted(TRANSITIONS))
    back = sub.add_parser("restore"); back.add_argument("--output", default="all")
    scheduled = sub.add_parser("apply-schedule", help="apply the image selected by a saved local-time schedule")
    scheduled.add_argument("name")
    import_video = sub.add_parser("import-video", help="validate and optimize a local video asset")
    import_video.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "doctor":
            result = capabilities(); print(json.dumps(result, indent=2)); return 0 if result["available"] else 1
        if args.command == "apply": print(apply(args.image_id, args.output, args.transition))
        elif args.command == "restore": print(restore(args.output))
        elif args.command == "apply-schedule": print(apply_schedule(args.name))
        else: print(json.dumps(live_assets.import_video(args.path), indent=2))
    except (LivewallError, live_assets.VideoAssetError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"iarch-livewall: {exc}\n")
    return 0

if __name__ == "__main__": raise SystemExit(main())
