# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Small validated plan overlay used by install.sh's explicit mode flags."""
from __future__ import annotations
import json
import os
import sys
import tempfile
from pathlib import Path

path = Path(sys.argv[1])
values = sys.argv[2:]
(session, session_set, themes, themes_set, engine, engine_set) = values
plan = json.loads(path.read_text(encoding="utf-8"))
deprecated = {"browser", "gaming", "players", "optional_all", "printer", "audio",
              "vlc_plugins", "flatpak_optional", "easyeffects", "dolby", "ddcutil"}
if deprecated.intersection(plan):
    print("Note: deprecated third-party software plan choices were ignored.", file=sys.stderr)
    for key in deprecated:
        plan.pop(key, None)
if session_set == "1":
    if session not in {"classic", "dynamic", "legacy", "all"}:
        raise SystemExit("invalid session mode")
    plan["session"] = session
    plan["sessions"] = [session] if session != "all" else ["classic", "dynamic", "legacy"]
if engine_set == "1":
    if engine not in {"classic", "dynamic"}:
        raise SystemExit("invalid login engine")
    plan["engine"] = engine
if themes_set == "1":
    available = {"ember", "gold-noir", "violet-dusk", "forest-mist", "mauve-eclipse", "crimson-flow",
                 "midnight-glass", "frosted-light", "aurora", "crimson-plasma", "tokyo-night-glass", "mono-ice"}
    selected = available if themes == "all" else set() if themes == "none" else set(themes.split(","))
    unknown = selected - available
    if unknown:
        raise SystemExit("unknown theme IDs: " + ", ".join(sorted(unknown)))
    plan["themes"] = sorted(selected)
temporary = path.with_name(path.name + ".tmp")
fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w", encoding="utf-8") as stream:
    json.dump(plan, stream, indent=2)
    stream.write("\n")
    stream.flush()
    os.fsync(stream.fileno())
os.replace(temporary, path)
