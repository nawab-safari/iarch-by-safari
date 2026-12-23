#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Inspect, preview and safely apply the shared look to installed apps."""
from __future__ import annotations

import argparse
import difflib
import json
import os
import sys
from pathlib import Path
from typing import Any, List

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "iarch/settings-app"))
sys.path.insert(0, str(ROOT))
from iarch_settings.look import app_settings, core, record
from iarch_settings.look.engine import Engine, EngineError


def _engine(home: Path) -> Engine:
    return Engine(ROOT, home, home / ".local/state/iarch")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="iarch-look", description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home(), help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=True)
    status = sub.add_parser("status", help="show app availability, management and drift")
    status.add_argument("--json", action="store_true")
    apply = sub.add_parser("apply", help="render and safely apply the effective look")
    apply.add_argument("apps", nargs="*")
    apply.add_argument("--dry-run", action="store_true")
    apply.add_argument("--no-shell-extras", action="store_true",
                       help="apply the fish look only; omit optional numbered fish extras")
    diff = sub.add_parser("diff", help="show the exact rendered changes for one app")
    diff.add_argument("app")
    revert = sub.add_parser("revert", help="restore the most recent per-app backup")
    revert.add_argument("app", nargs="?")
    revert.add_argument("--all", action="store_true")
    preview = sub.add_parser("preview", help="show palette and target preview")
    preview.add_argument("app", nargs="?")
    preview.add_argument("--output-dir", type=Path, help="render files under this scratch directory")
    doctor = sub.add_parser("doctor", help="check app tools, manifests and drift without writing")
    doctor.add_argument("app", nargs="?")
    sub.add_parser("undo", help="undo the last successful apply (10 minutes)")
    switches = sub.add_parser("enable", help="change a per-app switch in apps.json")
    switches.add_argument("app")
    switches.add_argument("state", choices=("on", "off"))
    return parser


def main(argv: List[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        state = _engine(args.home)
        look = record.effective(args.home)
        if args.command == "status":
            rows = state.app_status(look)
            if args.json:
                print(json.dumps(rows, indent=2))
            else:
                for row in rows:
                    print(f"{row['app']:10} {row['status']:14} enabled={str(row['enabled']).lower()}"
                          + (f"  last={row['last_applied']}" if row["last_applied"] else "")
                          + (f"  {row['target']}" if row["target"] else ""))
        elif args.command == "apply":
            for line in state.apply(args.apps, look, args.dry_run, args.no_shell_extras):
                print(line)
            if args.dry_run:
                for app in args.apps or [row["app"] for row in state.app_status(look) if row["enabled"]]:
                    manifest = state.manifests().get(app)
                    if manifest:
                        reload_argv = manifest.get("reload")
                        print(f"{app}: reload argv {json.dumps(reload_argv)}" if reload_argv
                              else f"{app}: reload none (configuration is read at next app start)")
        elif args.command == "diff":
            target, proposed = state.render_app(args.app, look)
            old = target.read_text(encoding="utf-8").splitlines(True) if target.is_file() else []
            new = proposed.decode().splitlines(True)
            sys.stdout.writelines(difflib.unified_diff(old, new, fromfile=str(target),
                                                       tofile=f"{target} (proposed)"))
        elif args.command == "revert":
            if args.all:
                for path in state.undo():
                    print(f"restored {path}")
            elif args.app:
                print(f"restored {state.revert(args.app)}")
            else:
                raise core.LookError("choose an app id or --all")
        elif args.command == "undo":
            for path in state.undo():
                print(f"restored {path}")
        elif args.command == "doctor":
            rows = state.app_status(look)
            if args.app:
                rows = [row for row in rows if row["app"] == args.app]
                if not rows:
                    raise core.LookError(f"unknown app {args.app!r}")
            for row in rows:
                manifest = state.manifests().get(row["app"])
                explanation = ("verified adapter available" if manifest else
                               "no verified adapter; safely skipped")
                if row["drifted"]:
                    explanation = "managed block drifted; inspect diff before applying"
                print(f"{row['app']}: {row['status']} — {explanation}")
        elif args.command == "preview":
            if args.output_dir:
                for path in state.render_to(args.output_dir, [args.app] if args.app else [], look):
                    print(f"rendered {path}")
            print(f"Look preview — {args.app or 'all apps'}")
            for role, color in look["palette"].items():
                if isinstance(color, str):
                    print(f"  {role:16} {color}")
            rows = state.app_status(look)
            for row in rows:
                if args.app is None or row["app"] == args.app:
                    print(f"  {row['app']}: {row['status']}"
                          + (f" → {row['target']}" if row["target"] else ""))
        elif args.command == "enable":
            destination = app_settings.set_enabled(args.app, args.state == "on", args.home)
            print(f"{args.app}: {args.state}; wrote {destination}")
    except (core.LookError, EngineError, OSError, ValueError) as exc:
        print(f"iarch-look: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
