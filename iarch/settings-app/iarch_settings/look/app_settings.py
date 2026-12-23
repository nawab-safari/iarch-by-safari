# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Versioned per-app enable switches with a schema-checked user override."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from . import core

REPO = Path(__file__).resolve().parents[4]


def path(home: Optional[Path] = None) -> Path:
    return (home or Path.home()) / ".config/iarch/apps.json"


def load(home: Optional[Path] = None) -> Dict[str, Any]:
    defaults = json.loads((REPO / "data/apps.default.json").read_text(encoding="utf-8"))
    target = path(home)
    if target.is_file():
        try:
            user = json.loads(target.read_text(encoding="utf-8"))
            if user.get("version") != 1 or not isinstance(user.get("apps"), dict):
                raise core.LookError("unsupported apps.json version; move it aside and re-run iarch-look")
            known = set(defaults["apps"])
            unknown = set(user["apps"]) - known
            if unknown:
                raise core.LookError(f"apps.json has unknown app ids: {', '.join(sorted(unknown))}")
            if any(type(value) is not bool for value in user["apps"].values()):
                raise core.LookError("apps.json switches must be booleans")
            defaults["apps"].update(user["apps"])
        except (ValueError, AttributeError) as exc:
            raise core.LookError(f"cannot read {target}: {exc}; repair or move the file aside") from exc
    settings = (home or Path.home()) / ".config/iarch/settings.json"
    if settings.is_file():
        try:
            user_settings = json.loads(settings.read_text(encoding="utf-8"))
            overrides = user_settings.get("look_apps", {})
            if not isinstance(overrides, dict):
                raise core.LookError("settings.json look_apps must be an object")
            unknown = set(overrides) - set(defaults["apps"])
            if unknown:
                raise core.LookError(f"settings.json has unknown look_apps ids: {', '.join(sorted(unknown))}")
            if any(type(value) is not bool for value in overrides.values()):
                raise core.LookError("settings.json look_apps switches must be booleans")
            defaults["apps"].update(overrides)
        except (ValueError, AttributeError) as exc:
            raise core.LookError(f"cannot read {settings}: {exc}; repair or move the file aside") from exc
    if any(name not in defaults["apps"] or type(value) is not bool
           for name, value in defaults["apps"].items()):
        raise core.LookError(f"{target} has unknown apps or non-boolean switches; repair the file")
    return defaults


def set_enabled(app: str, enabled: bool, home: Optional[Path] = None) -> Path:
    if type(enabled) is not bool:
        raise core.LookError("app enable switch must be a boolean")
    record = load(home)
    if app not in record["apps"]:
        raise core.LookError(f"unknown app {app!r}; supported ids: {', '.join(record['apps'])}")
    record["apps"][app] = bool(enabled)
    target = path(home)
    target.parent.mkdir(parents=True, exist_ok=True)
    schema_path = REPO / "data/schemas/apps.schema.json"
    try:
        import jsonschema
        jsonschema.validate(record, json.loads(schema_path.read_text(encoding="utf-8")))
    except ImportError:
        if set(record) != {"_copyright", "version", "apps"}:
            raise core.LookError("apps.json schema validation requires jsonschema")
    except Exception as exc:
        raise core.LookError(f"apps.json is invalid: {exc}") from exc
    base = home or Path.home()
    settings_path = base / ".config/iarch/settings.json"
    defaults_path = REPO / "data/settings.default.json"
    settings = json.loads(settings_path.read_text(encoding="utf-8")) if settings_path.is_file() else json.loads(defaults_path.read_text(encoding="utf-8"))
    settings.setdefault("look_apps", {}).update(record["apps"])
    try:
        import jsonschema
        jsonschema.validate(settings, json.loads((REPO / "data/schemas/settings.schema.json").read_text(encoding="utf-8")))
    except ImportError:
        if set(settings["look_apps"]) != set(record["apps"]):
            raise core.LookError("settings schema validation requires jsonschema")
    except Exception as exc:
        raise core.LookError(f"settings.json is invalid: {exc}") from exc
    backup_dir = base / ".local/state/iarch/backups"
    previous = settings_path.read_bytes() if settings_path.is_file() else None
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        core.atomic_write(settings_path, (json.dumps(settings, indent=2) + "\n").encode(), backup_dir)
        core.atomic_write(target, (json.dumps(record, indent=2) + "\n").encode(), backup_dir)
    except OSError:
        if previous is None:
            settings_path.unlink(missing_ok=True)
        else:
            core.atomic_write(settings_path, previous, backup_dir)
        raise
    return target
