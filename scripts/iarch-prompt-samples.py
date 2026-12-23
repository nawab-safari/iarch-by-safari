#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Print deterministic, non-executing shell prompt preset previews."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/shell/prompt-presets.json"


def nerd_font_available() -> bool:
    """Check the selected mono face without installing fonts or invoking a shell."""
    if not shutil.which("fc-match"):
        return False
    try:
        sys.path.insert(0, str(ROOT / "iarch/settings-app"))
        from iarch_settings.look.record import effective
        family = effective(Path.home())["fonts"]["mono"]
        result = subprocess.run(["fc-match", "-f", "%{family}", family],
                                check=False, capture_output=True, text=True, timeout=2)
    except (OSError, KeyError, ValueError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and "nerd font" in result.stdout.casefold()


def render(ascii_only: Optional[bool] = None) -> str:
    if ascii_only is None:
        ascii_only = not nerd_font_available()
    record = json.loads(DATA.read_text(encoding="utf-8"))
    symbol = record["symbols"]["success"]["ascii" if ascii_only else "nerd"]
    output = ["iArch shell prompt samples", "ASCII fallback" if ascii_only else "Nerd Font detected", ""]
    for key, preset in record["presets"].items():
        if key == "pure-fish":
            body = "~/project " + symbol + " " + ("git:main" if ascii_only else "")
        else:
            body = "~/project  " + ("git:main " if "$git_branch" in preset["format"] else "") + symbol
        output.extend((f"{preset['label']} ({key})", body, ""))
    return "\n".join(output)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--ascii", action="store_true", default=None, help="force the ASCII sample")
    choice.add_argument("--nerd", action="store_true", default=None, help="force the Nerd Font sample")
    args = parser.parse_args()
    print(render(True if args.ascii else False if args.nerd else None))
