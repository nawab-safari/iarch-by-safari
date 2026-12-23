# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Record validation and safe, reversible managed-file updates.

Inputs are JSON records and literal templates; outputs are rendered strings and files
under an explicitly supplied home directory. No template is executable and no shell is
invoked here.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Tuple

VARIABLE = re.compile(r"\{\{\s*([a-z][a-z0-9_-]*(?:\.[a-z][a-z0-9_-]*)*)\s*\}\}")
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
OPEN = "# >>> iArch >>>"
CLOSE = "# <<< iArch <<<"


class LookError(ValueError):
    """Invalid look/template/managed file, with a user-actionable explanation."""


def validate_look(record: Mapping[str, Any]) -> None:
    """Reject undeclared fields and malformed semantic color roles."""
    allowed = {"_copyright", "version", "palette", "fonts", "shape", "effects", "icons", "cursor", "motion", "apps", "contrast_adjustments"}
    unknown = set(record) - allowed
    if unknown:
        raise LookError("unknown look keys: " + ", ".join(sorted(unknown)))
    if record.get("version") != 1:
        raise LookError("look version must be 1; export it with this version of iArch")
    palette = record.get("palette", {})
    required_roles = {"background", "background-alt", "surface", "surface-high", "outline",
                      "text", "text-muted", "accent", "accent-2", "success", "warning",
                      "danger", "info", "selection", "cursor", "link", "ansi"}
    if not isinstance(palette, Mapping):
        raise LookError("palette must be an object")
    if required_roles - set(palette):
        raise LookError("palette is missing roles: " + ", ".join(sorted(required_roles - set(palette))))
    if set(palette) - required_roles:
        raise LookError("unknown palette roles: " + ", ".join(sorted(set(palette) - required_roles)))
    for role, value in palette.items():
        if role == "ansi":
            if not isinstance(value, list) or len(value) != 16 or any(
                    not isinstance(color, str) or not HEX.fullmatch(color) for color in value):
                raise LookError("palette.ansi must contain exactly 16 six-digit hexadecimal colours")
            continue
        if not isinstance(role, str) or not isinstance(value, str) or not HEX.fullmatch(value):
            raise LookError(f"palette.{role} must be a six-digit hexadecimal colour")


def _resolve(record: Mapping[str, Any], path: str) -> Any:
    bits = path.split(".")
    fmt = bits.pop() if bits[-1] in ("hex", "rgb") else "hex"
    value: Any = record
    for key in bits:
        if not isinstance(value, Mapping) or key not in value:
            raise LookError(f"template asks for missing look value {path!r}")
        value = value[key]
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise LookError(f"template value {path!r} is not a semantic hex colour")
    rgb = tuple(int(value[i:i+2], 16) for i in (1, 3, 5))
    return ", ".join(map(str, rgb)) if fmt == "rgb" else value


def render(template: str, record: Mapping[str, Any]) -> str:
    """Render only named substitutions; unknown syntax and values fail closed."""
    validate_look(record)
    def replace(match: re.Match[str]) -> str:
        return str(_resolve(record, match.group(1)))
    result = VARIABLE.sub(replace, template)
    if "{{" in result or "}}" in result:
        raise LookError("template contains an unsupported or malformed substitution")
    return result


def merge_managed(existing: str, content: str, open_marker: str = OPEN,
                  close_marker: str = CLOSE) -> Tuple[str, bool]:
    """Replace one marker block; preserve bytes outside it, detect hand-edited drift."""
    if (open_marker in existing) != (close_marker in existing):
        raise LookError("managed block markers are incomplete; preserve the file and repair the markers")
    if existing.count(open_marker) > 1 or existing.count(close_marker) > 1:
        raise LookError("multiple managed blocks found; refusing an ambiguous edit")
    block = f"{open_marker}\n{content.rstrip()}\n{close_marker}"
    if open_marker in existing:
        start, end = existing.index(open_marker), existing.index(close_marker) + len(close_marker)
        old = existing[start:end]
        # Hash is supplied in a sidecar by callers for drift checks; callers can compare
        # the block's recorded hash before invoking this deterministic merger.
        return existing[:start] + block + existing[end:], old != block
    separator = "" if not existing or existing.endswith("\n") else "\n"
    return existing + separator + block + "\n", False


def atomic_write(path: Path, content: bytes, backup_dir: Path, keep: int = 5) -> Optional[Path]:
    """Backup old bytes, then replace atomically on the same filesystem."""
    if keep < 1:
        raise LookError("backup rotation must retain at least one copy")
    path.parent.mkdir(parents=True, exist_ok=True)
    backup: Optional[Path] = None
    if path.exists():
        backup_dir.mkdir(parents=True, exist_ok=True)
        identity = hashlib.sha256(str(path.resolve()).encode("utf-8")).hexdigest()[:8]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
        prefix = f"{path.name}.{identity}"
        backup = backup_dir / f"{prefix}.{digest}.bak"
        if not backup.exists():
            shutil.copy2(path, backup)
        backups = sorted(backup_dir.glob(f"{prefix}.*.bak"), key=lambda p: p.stat().st_mtime_ns, reverse=True)
        for stale in backups[keep:]:
            stale.unlink()
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return backup


def target_path(home: Path, relative: str) -> Path:
    """Resolve a manifest target confined to HOME; reject traversal and absolute paths."""
    candidate = Path(relative)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise LookError("manifest target must be a relative path inside the user's home")
    resolved = (home / candidate).resolve()
    try:
        resolved.relative_to(home.resolve())
    except ValueError as exc:
        raise LookError("manifest target escapes the user's home") from exc
    return resolved


def drifted(block: str, expected_sha256: str) -> bool:
    """Compare managed text to the stored digest without exposing file contents."""
    actual = hashlib.sha256(block.encode("utf-8")).hexdigest()
    return actual != expected_sha256
