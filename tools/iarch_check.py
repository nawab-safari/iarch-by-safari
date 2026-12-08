#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Is this checkout installed on this machine, and does it work? Read-only.

`scripts/iarch-check.sh` is the launcher; this is the checks. The distinction the
tool is built on is between three answers, because two would lie:

``ok``
    something was found and looked right;
``warn``
    something is missing or unreadable, the session can still start, and here is
    the command that would fix it;
``fail``
    the session this checkout describes cannot start as installed.

A missing optional package is a ``warn``. A pack with a broken JSON document, a
sound file that is not the format the pack declares, a theme selection naming a
pack that is not there, or a checkout whose own payload is absent is a ``fail``,
because each of those means a step of the install did not take effect.

Nothing here writes, installs, starts or stops anything, and nothing needs root:
every check is a file read or a `command -v`. That is what makes it safe to run
on a machine before deciding to change it, and safe to paste into a bug report.

Usage
    iarch-check                    the report, one line per finding
    iarch-check --json             the same findings, for a bug report
    iarch-check --quiet            only the failures and the summary
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import wave
from pathlib import Path
from typing import Dict, List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from iarch.lib import configstore  # noqa: E402

OK, WARN, FAIL = "ok", "warn", "fail"

#: The six packs this build ships. Named here rather than discovered, so a pack that
#: disappears from the checkout is a failure instead of a shorter list.
PACKS = ("ember", "gold-noir", "violet-dusk", "forest-mist", "mauve-eclipse", "crimson-flow")
#: The seven documents every pack ships, named as `theme_pack_validate.FILES` names them,
#: plus the `wallpapers/` folder of one record per recipe.
PACK_FILES = ("theme", "palette", "layout", "apps", "hypr", "motion", "sounds")
SOUND_EVENTS = ("notification", "volume", "switch")
#: 48 kHz, 16-bit, mono: what gen_sounds.py writes and what the sounds schema allows.
SOUND_RATE, SOUND_WIDTH, SOUND_CHANNELS = 48000, 2, 1
#: Commands the session configuration actually calls by name, and what provides them.
SESSION_COMMANDS = {
    "iarch-theme": ("scripts/iarch-link-cli.sh", "puts the iArch commands on PATH"),
    "iarch-keybinds": ("scripts/iarch-link-cli.sh", "the recovery bind runs it"),
    "iarch-check": ("scripts/iarch-link-cli.sh", "is the command that prints this report"),
    "quickshell": ("install.sh", "runs the experimental shell"),
    "Hyprland": ("install.sh", "is the compositor this session is written for"),
    "hyprctl": ("install.sh", "asks the running compositor"),
    "paplay": ("install.sh", "plays the theme's sounds"),
    "wpctl": ("install.sh", "reads and sets the volume"),
    "grim": ("install.sh", "takes screenshots"),
}
#: Things the shell uses when present; absence is a warning, never a failure.
OPTIONAL_COMMANDS = ("wl-copy", "slurp", "playerctl", "brightnessctl", "swaync")


class Finding:
    """One answer about one thing, with the fix when there is one."""

    __slots__ = ("check", "status", "message", "fix")

    def __init__(self, check: str, status: str, message: str, fix: str = ""):
        self.check = check
        self.status = status
        self.message = message
        self.fix = fix

    def as_dict(self) -> Dict[str, str]:
        out = {"check": self.check, "status": self.status, "message": self.message}
        if self.fix:
            out["fix"] = self.fix
        return out

    def line(self) -> str:
        mark = {OK: "  ok  ", WARN: " warn ", FAIL: " FAIL "}[self.status]
        return f"[{mark}] {self.check}: {self.message}" + (f"  →  {self.fix}" if self.fix else "")


def _version(root: Path) -> str:
    try:
        return (root / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def check_checkout(root: Path) -> List[Finding]:
    findings = []
    version = _version(root)
    if version:
        findings.append(Finding("checkout", OK, f"version {version} at {root}"))
    else:
        findings.append(Finding("checkout", FAIL, f"no VERSION file under {root}",
                                "run this from a checkout of the repository"))
    for relative in ("iarch/shell/shell.qml", "data/design/themes.json", "iarch/cli/theme_pack_cli.py"):
        path = root / relative
        findings.append(Finding(f"checkout/{relative}", OK if path.exists() else FAIL,
                                "present" if path.exists() else "missing from the checkout",
                                "" if path.exists() else "the checkout is incomplete; re-clone it"))
    return findings


def check_packs(root: Path, env=None) -> List[Finding]:
    """Every shipped pack: present, schema-valid, and with sounds in the declared format."""
    findings = []
    try:
        from iarch.cli.theme_pack_validate import PackError, validate_pack
    except ImportError as exc:
        return [Finding("packs", WARN, f"packs cannot be validated: {exc}",
                        "install python-jsonschema (install.sh installs it with the shell)")]
    for pack_id in PACKS:
        directory = root / "data" / "themes" / pack_id
        missing = [name for name in PACK_FILES if not (directory / f"{name}.json").is_file()]
        if not any((directory / "wallpapers").glob("*.json")):
            missing.append("wallpapers/*.json")
        if missing:
            findings.append(Finding(f"pack/{pack_id}", FAIL,
                                    "missing " + ", ".join(f"{name}.json" for name in missing),
                                    "the checkout is incomplete; re-clone it"))
            continue
        try:
            validate_pack(directory)
        except PackError as exc:
            findings.append(Finding(f"pack/{pack_id}", FAIL, f"invalid: {exc}",
                                    "this pack will not apply; re-clone the checkout"))
        else:
            findings.append(Finding(f"pack/{pack_id}", OK,
                                    "valid, seven documents and a wallpaper record"))
        # The sounds are reported even when the pack does not validate: "pack invalid"
        # and "this one sound is not 48 kHz" are different repairs, and a person who
        # sees only the first has to guess which.
        findings.extend(check_sounds(directory, pack_id))
    return findings


def check_sounds(directory: Path, pack_id: str) -> List[Finding]:
    findings = []
    try:
        sounds = json.loads((directory / "sounds.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [Finding(f"sounds/{pack_id}", FAIL, f"sounds.json cannot be read: {exc}")]
    events = sounds.get("events", {})
    for event in SOUND_EVENTS:
        record = events.get(event, {})
        name = record.get("file", "")
        path = directory / name if name else None
        if not record.get("enabled"):
            findings.append(Finding(f"sounds/{pack_id}/{event}", WARN, "disabled in the pack"))
            continue
        if path is None or not path.is_file():
            findings.append(Finding(f"sounds/{pack_id}/{event}", FAIL,
                                    f"{name or 'no file'} is missing",
                                    "the pack will fall back to silence; re-clone the checkout"))
            continue
        try:
            with wave.open(str(path), "rb") as handle:
                shape = (handle.getframerate(), handle.getsampwidth(), handle.getnchannels())
                duration = handle.getnframes() / handle.getframerate()
        except (wave.Error, OSError) as exc:
            findings.append(Finding(f"sounds/{pack_id}/{event}", FAIL, f"{name} is not a WAV: {exc}"))
            continue
        if shape != (SOUND_RATE, SOUND_WIDTH, SOUND_CHANNELS):
            findings.append(Finding(f"sounds/{pack_id}/{event}", FAIL,
                                    f"{name} is {shape[0]} Hz/{shape[1] * 8}-bit/{shape[2]} ch, "
                                    "not 48000 Hz/16-bit/mono",
                                    f"regenerate with python3 iarch/cli/gen_sounds.py --theme {pack_id}"))
            continue
        findings.append(Finding(f"sounds/{pack_id}/{event}", OK, f"{name}, {duration:.2f}s"))
    return findings


def check_commands() -> List[Finding]:
    findings = []
    for command, (provider, why) in SESSION_COMMANDS.items():
        found = shutil.which(command)
        if found:
            findings.append(Finding(f"command/{command}", OK, found))
        else:
            # The fix is the launcher as the person runs it; the linker writes into
            # their own ~/.local/bin and needs no root.
            fix = "./scripts/iarch-link-cli.sh" if provider == "scripts/iarch-link-cli.sh" else f"sudo ./{provider}"
            findings.append(Finding(f"command/{command}", WARN,
                                    f"not on PATH; {why}", fix))
    for command in OPTIONAL_COMMANDS:
        found = shutil.which(command)
        findings.append(Finding(f"optional/{command}", OK if found else WARN,
                                found or "not installed; the feature that uses it stays hidden"))
    return findings


def check_python() -> List[Finding]:
    findings = []
    if sys.version_info < (3, 10):
        findings.append(Finding("python", FAIL, f"{sys.version.split()[0]}; 3.10 or newer is required",
                                "install python 3.10+ and rerun"))
    else:
        findings.append(Finding("python", OK, sys.version.split()[0]))
    for module in ("jsonschema", "PIL"):
        try:
            __import__(module)
            findings.append(Finding(f"module/{module}", OK, "importable"))
        except ImportError:
            findings.append(Finding(f"module/{module}", WARN,
                                    "not importable; pack validation and wallpaper rendering are off",
                                    "sudo pacman -S python-jsonschema python-pillow"))
    return findings


def check_user(env=None) -> List[Finding]:
    """What the session reads from the person's own home directory."""
    findings = []
    config = configstore.config_dir(env)
    selection = config / "theme.json"
    if not selection.is_file():
        findings.append(Finding("theme/selection", WARN,
                                f"{selection} is absent, so the default preset applies",
                                "iarch-theme apply gold-noir"))
        return findings
    try:
        record = json.loads(selection.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [Finding("theme/selection", FAIL, f"{selection} cannot be read: {exc}",
                        "delete it to fall back to the default preset, or re-apply a theme")]
    active = record.get("id") if isinstance(record, dict) else None
    if not isinstance(active, str) or not active:
        findings.append(Finding("theme/selection", FAIL, f"{selection} names no theme",
                                "iarch-theme apply gold-noir"))
        return findings
    engine = record.get("engine", "classic") if isinstance(record, dict) else "classic"
    findings.append(Finding("theme/selection", OK, f"{active} ({engine})"))
    if engine == "ishell":
        from iarch.cli import theme_packs
        try:
            theme_packs.find_dynamic(active, env)
        except Exception as exc:  # PackError, or the catalogue's own validation
            findings.append(Finding("theme/installed", FAIL, f"{active} is selected but not installed: {exc}",
                                    f"iarch-theme apply {PACKS[0]}"))
        else:
            findings.append(Finding("theme/installed", OK, f"{active} is in this checkout"))
    linked = config / "quickshell" / "iarch"
    if linked.is_symlink() or linked.exists():
        findings.append(Finding("shell/link", OK, f"{linked} → {os.path.realpath(linked)}"))
    else:
        findings.append(Finding("shell/link", WARN, f"{linked} is absent; the experimental shell is not linked",
                                "iarch-shell-switch --install, or re-run sudo ./install.sh"))
    quotes = config / "quotes.txt"
    if quotes.is_file():
        findings.append(Finding("panels/quotes", OK, f"{quotes}"))
    else:
        findings.append(Finding("panels/quotes", WARN,
                                f"{quotes} is absent; the quote card says so instead of failing",
                                "cp data/quotes.example.txt ~/.config/iarch/quotes.txt"))
    return findings


def collect(root: Path = ROOT, env=None) -> List[Finding]:
    findings = check_checkout(root)
    findings.extend(check_user(env))
    findings.extend(check_python())
    findings.extend(check_packs(root, env))
    findings.extend(check_commands())
    return findings


def summarise(findings: Sequence[Finding]) -> Dict[str, int]:
    counts = {OK: 0, WARN: 0, FAIL: 0}
    for finding in findings:
        counts[finding.status] += 1
    return counts


def exit_code(findings: Sequence[Finding]) -> int:
    return 1 if any(finding.status == FAIL for finding in findings) else 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Read-only check that this checkout works on this machine.")
    parser.add_argument("--repo", type=Path, default=ROOT, help="the checkout to check")
    parser.add_argument("--json", action="store_true", help="print the findings as JSON")
    parser.add_argument("--quiet", action="store_true", help="print only warnings, failures and the summary")
    args = parser.parse_args(argv)
    root = args.repo.expanduser()
    if not (root / "VERSION").is_file():
        print(f"iarch-check: {root} is not a checkout of this repository", file=sys.stderr)
        return 2
    findings = collect(root)
    counts = summarise(findings)
    if args.json:
        print(json.dumps({"version": _version(root), "root": str(root), "counts": counts,
                          "findings": [finding.as_dict() for finding in findings]}, indent=2))
    else:
        print(f"iArch by Safari {_version(root) or '?'} — checking {root}\n")
        for finding in findings:
            if args.quiet and finding.status == OK:
                continue
            print(finding.line())
        print(f"\n{counts[OK]} ok, {counts[WARN]} warnings, {counts[FAIL]} failures")
        if counts[FAIL]:
            print("The session this checkout describes cannot start as installed; fix the failures above.")
        elif counts[WARN]:
            print("The essentials are present. A warning is a missing extra, not a broken install.")
        else:
            print("Everything this checkout can check is in place.")
    return exit_code(findings)


if __name__ == "__main__":
    raise SystemExit(main())
