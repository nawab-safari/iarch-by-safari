# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Safe, reversible Thunar GTK3 stylesheet presets.

Only the documented GTK CSS file is touched. A CSS-comment marker pair preserves all
user-owned bytes outside our block; the one-step Undo refuses to overwrite later edits.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any, Dict, Mapping, Optional
from ..look import core
from ..paths import repo_root

OPEN = "/* >>> iArch managed >>> */"
CLOSE = "/* <<< iArch managed <<< */"
UNDO: Dict[str, Any] = {}
BEHAVIOR_UNDO: Dict[str, Any] = {}

class ThunarError(ValueError):
    pass

def preset_record(root: Optional[Path] = None) -> Dict[str, Any]:
    root = root or repo_root()
    record = json.loads((root / "data/design/thunar-presets.json").read_text(encoding="utf-8"))
    if record.get("version") != 1 or len(record.get("presets", {})) != 4:
        raise ThunarError("Thunar presets are malformed")
    return record

def preset_ids(root: Optional[Path] = None):
    return tuple(preset_record(root)["presets"])

def _css(name: str, palette: Mapping[str, str], root: Optional[Path]) -> str:
    record = preset_record(root)
    try:
        preset = record["presets"][name]
        background, surface = palette["background"], palette["surface"]
        text, accent = palette["text"], palette[preset["selection"]]
    except (KeyError, TypeError) as exc:
        raise ThunarError(f"unknown preset or incomplete palette: {name}") from exc
    density = float(preset["density"])
    if not 0.5 <= density <= 1.5:
        raise ThunarError("preset density is outside the supported range")
    padding = f"{6 * density:.2f}px"
    return (f"ThunarWindow {{ background-color: {background}; color: {text}; }}\n"
            f"ThunarWindow treeview.view, ThunarWindow iconview.view {{ background-color: {surface}; color: {text}; }}\n"
            f"ThunarWindow treeview.view:selected, ThunarWindow iconview.view:selected {{ background-color: {accent}; color: {text}; }}\n"
            f"ThunarWindow treeview.view cell {{ padding-top: {padding}; padding-bottom: {padding}; }}\n")

def apply_preset(name: str, home: Path, palette: Mapping[str, str], *, root: Optional[Path] = None) -> Path:
    """Atomically merge the selected, validated preset into GTK3's user CSS."""
    record = preset_record(root)
    if name not in record["presets"]:
        raise ThunarError(f"unknown Thunar preset: {name}")
    target = home / ".config/gtk-3.0/gtk.css"
    before = target.read_bytes() if target.exists() else None
    old = before.decode("utf-8") if before else ""
    merged, _ = core.merge_managed(old, _css(name, palette, root), OPEN, CLOSE)
    core.atomic_write(target, merged.encode("utf-8"), home / ".local/state/iarch/backups")
    UNDO.clear()
    UNDO.update(path=target, before=before, after=merged.encode("utf-8"))
    return target

def managed_bookmarks(home: Path) -> Dict[str, Path]:
    """Only existing standard folders; each URI is generated from a local path."""
    folders = {"Home": home, "Downloads": home / "Downloads", "Desktop": home / "Desktop"}
    result = {}
    for label, path in folders.items():
        if path.is_dir():
            result[label] = path
    return result

def add_standard_bookmarks(home: Path) -> Path:
    """Append missing standard-folder bookmarks without replacing user lines."""
    target = home / ".config/gtk-3.0/bookmarks"
    before = target.read_bytes() if target.exists() else b""
    text = before.decode("utf-8")
    lines = text.splitlines()
    for label, path in managed_bookmarks(home).items():
        line = f"{path.as_uri()} {label}"
        if line not in lines:
            lines.append(line)
    result = "\n".join(lines) + ("\n" if lines else "")
    core.atomic_write(target, result.encode("utf-8"), home / ".local/state/iarch/backups")
    return target

def remove_standard_bookmarks(home: Path) -> bool:
    """Remove only exact iArch standard-folder URI lines; preserve all other lines."""
    target = home / ".config/gtk-3.0/bookmarks"
    if not target.is_file():
        return False
    managed = {f"{path.as_uri()} {label}" for label, path in managed_bookmarks(home).items()}
    before = target.read_bytes()
    lines = before.decode("utf-8").splitlines(keepends=True)
    kept = [line for line in lines if line.rstrip("\r\n") not in managed]
    if len(kept) == len(lines):
        return False
    core.atomic_write(target, "".join(kept).encode("utf-8"), home / ".local/state/iarch/backups")
    return True

def hidden_files_enabled() -> Optional[bool]:
    from .runner import run
    result = run("xfconf-query", ("-c", "thunar", "-p", "/last-show-hidden"))
    if result.verdict != "ok" or result.stdout.strip().lower() not in ("true", "false"):
        return None
    return result.stdout.strip().lower() == "true"

def hidden_files_status() -> str:
    """Read the supported boolean property; absence stays explicitly unverified."""
    from .runner import run
    result = run("xfconf-query", ("-c", "thunar", "-p", "/last-show-hidden"))
    if result.verdict != "ok":
        return result.reason or "Thunar hidden-file setting is not available."
    value = result.stdout.strip().lower()
    if value not in ("true", "false"):
        return "Thunar returned an unrecognized hidden-file value; no change is offered."
    return "Hidden files are shown." if value == "true" else "Hidden files are hidden."

def set_hidden_files(enabled: bool) -> str:
    """Set only Thunar's boolean hidden-file preference via an argv-only xfconf call."""
    if type(enabled) is not bool:
        raise ThunarError("hidden-files control must be boolean")
    from .runner import run
    query = run("xfconf-query", ("-c", "thunar", "-p", "/last-show-hidden"))
    if query.verdict != "ok" or query.stdout.strip().lower() not in ("true", "false"):
        return query.reason or "Thunar hidden-file setting could not be read; no change made."
    old = query.stdout.strip().lower() == "true"
    result = run("xfconf-query", ("-c", "thunar", "-p", "/last-show-hidden", "--create",
                                   "-t", "bool", "-s", "true" if enabled else "false"))
    if result.verdict == "ok":
        BEHAVIOR_UNDO.clear()
        BEHAVIOR_UNDO.update(previous=old, current=enabled)
        return "Hidden files shown." if enabled else "Hidden files hidden."
    return result.reason or "Thunar did not accept the hidden-file preference."

def undo_hidden_files() -> str:
    if not BEHAVIOR_UNDO:
        return "No recent hidden-file change is available to undo."
    current = hidden_files_status()
    expected = "Hidden files are shown." if BEHAVIOR_UNDO["current"] else "Hidden files are hidden."
    if current != expected:
        return "Thunar's hidden-file setting changed since apply; refusing stale Undo."
    previous = bool(BEHAVIOR_UNDO["previous"])
    result = set_hidden_files(previous)
    if not result.startswith("Hidden files"):
        return result
    BEHAVIOR_UNDO.clear()
    return "Restored the previous hidden-file setting."

MANAGED_ACTION_ID = "iarch-open-default-app"

def _managed_action() -> Any:
    import xml.etree.ElementTree as ET
    action = ET.Element("action")
    for tag, value in (("icon", "system-run"), ("name", "Open with default application"),
                       ("unique-id", MANAGED_ACTION_ID), ("command", "xdg-open %f"),
                       ("description", "Open the selected item with the system default application"),
                       ("patterns", "*")):
        ET.SubElement(action, tag).text = value
    for tag in ("audio-files", "image-files", "other-files", "text-files", "video-files", "directories"):
        ET.SubElement(action, tag)
    return action

def merge_managed_action(home: Path) -> Path:
    """Add one fixed, non-user-authored UCA record while preserving other actions."""
    import xml.etree.ElementTree as ET
    target = home / ".config/Thunar/uca.xml"
    if target.exists():
        try:
            parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
            root = ET.fromstring(target.read_bytes(), parser=parser)
        except (OSError, ET.ParseError) as exc:
            raise ThunarError(f"custom actions file is malformed; left untouched: {exc}") from exc
        if root.tag != "actions":
            raise ThunarError("custom actions file has an unexpected root; left untouched")
    else:
        root = ET.Element("actions")
    found = [child for child in root.findall("action")
             if child.findtext("unique-id") == MANAGED_ACTION_ID]
    for child in found:
        root.remove(child)
    root.append(_managed_action())
    payload = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    core.atomic_write(target, payload, home / ".local/state/iarch/backups")
    return target

def remove_managed_action(home: Path) -> bool:
    """Remove only the action with iArch's fixed unique ID."""
    import xml.etree.ElementTree as ET
    target = home / ".config/Thunar/uca.xml"
    if not target.is_file():
        return False
    try:
        parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
        root = ET.fromstring(target.read_bytes(), parser=parser)
    except (OSError, ET.ParseError) as exc:
        raise ThunarError(f"custom actions file is malformed; left untouched: {exc}") from exc
    found = [child for child in root.findall("action")
             if child.findtext("unique-id") == MANAGED_ACTION_ID]
    if not found:
        return False
    for child in found:
        root.remove(child)
    core.atomic_write(target, ET.tostring(root, encoding="utf-8", xml_declaration=True),
                      home / ".local/state/iarch/backups")
    return True

def add_managed_accelerator(home: Path, accelerator: str = "<Primary><Alt>o") -> Path:
    """Bind the managed UCA action; refuse key theft and preserve unrelated accelerators."""
    import re
    if not re.fullmatch(r"<Primary><Alt>[a-z]", accelerator):
        raise ThunarError("accelerator must use the supported Ctrl+Alt+letter form")
    target = home / ".config/Thunar/accels.scm"
    path = f"<Actions>/ThunarActions/{MANAGED_ACTION_ID}"
    before = target.read_text(encoding="utf-8") if target.exists() else ""
    lines = before.splitlines()
    for line in lines:
        match = re.search(r'gtk_accel_path\s+"([^"]+)"\s+"([^"]+)"', line)
        if not match:
            continue
        if match.group(1) == path:
            if match.group(2) == accelerator:
                return target
            continue
        if match.group(2) == accelerator:
            raise ThunarError(f"{accelerator} is already assigned to {match.group(1)}")
    lines = [line for line in lines if path not in line]
    lines.append(f' (gtk_accel_path "{path}" "{accelerator}")')
    core.atomic_write(target, ("\n".join(lines) + "\n").encode("utf-8"),
                      home / ".local/state/iarch/backups")
    return target

def remove_managed_accelerator(home: Path) -> bool:
    """Delete only the accelerator row belonging to the fixed managed action path."""
    target = home / ".config/Thunar/accels.scm"
    if not target.is_file():
        return False
    path = f"<Actions>/ThunarActions/{MANAGED_ACTION_ID}"
    before = target.read_text(encoding="utf-8")
    lines = before.splitlines(keepends=True)
    kept = [line for line in lines if path not in line]
    if len(kept) == len(lines):
        return False
    core.atomic_write(target, "".join(kept).encode("utf-8"), home / ".local/state/iarch/backups")
    return True

def optional_thumbnailers() -> str:
    """Report installed thumbnailer helpers without installing or enabling them."""
    import shutil
    names = ("tumblerd", "ffmpegthumbnailer", "gdk-pixbuf-thumbnailer")
    present = [name for name in names if shutil.which(name)]
    return ("Detected: " + ", ".join(present)) if present else "No supported optional thumbnailer binary detected."

def custom_action_file_status(home: Path) -> str:
    """Validate the user's existing action XML read-only; never rewrite malformed XML."""
    import xml.etree.ElementTree as ET
    path = home / ".config/Thunar/uca.xml"
    if not path.exists():
        return "No custom action file exists yet."
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as exc:
        return f"Custom action XML is unreadable; preserved: {exc}"
    if root.tag != "actions":
        return "Custom action XML has an unexpected root; preserved."
    return f"Custom action XML is valid; {len(root.findall('action'))} actions found."

def undo(home: Path) -> bool:
    """Restore previous stylesheet only if our exact output is still present."""
    if not UNDO or UNDO.get("path") != home / ".config/gtk-3.0/gtk.css":
        return False
    target: Path = UNDO["path"]
    if not target.is_file() or target.read_bytes() != UNDO["after"]:
        raise ThunarError("GTK stylesheet changed after applying the preset; refusing stale Undo")
    before = UNDO["before"]
    if before is None:
        target.unlink()
    else:
        core.atomic_write(target, before, home / ".local/state/iarch/backups")
    UNDO.clear()
    return True
