# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Safe actions and read-only status for Apps and Terminals cards."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from iarch_settings.look import app_settings, record
from iarch_settings.look.engine import Engine, EngineError

APP_IDS = ("fish", "prompt", "kitty", "thunar", "bar", "dock", "wallpaper")
REPO = Path(__file__).resolve().parents[4]


def _engine() -> Engine:
    home = Path.home()
    return Engine(REPO, home, home / ".local/state/iarch")


def app_states() -> Dict[str, Dict[str, Any]]:
    """Availability, managed drift and target for each card."""
    return {row["app"]: row for row in _engine().app_status(record.effective())}


def status(app: str) -> str:
    """One card's state chip sentence."""
    state = app_states().get(app)
    if not state:
        return "No app record is available."
    message = state["status"].title()
    if state["drifted"]:
        message += " — the managed section was edited outside iArch. Review Diff first."
    elif not state["installed"]:
        message += " — skipped; iArch never installs apps."
    elif not state["managed"]:
        message += " — no verified template has been applied yet."
    return message


def preview(app: str) -> str:
    """Read-only preview text, without changing the user's files."""
    try:
        target, content = _engine().render_app(app, record.effective())
    except EngineError as exc:
        return str(exc)
    return f"Preview for {app} → {target}\n{content.decode('utf-8')}"


def open_config_folder(app: str) -> str:
    """Open only the containing directory, by an argv list, if xdg-open is present."""
    manifest = _engine().manifests().get(app)
    directory = manifest["_target"].parent if manifest else Path.home() / ".config"
    opener = shutil.which("xdg-open")
    if not opener:
        return f"Config folder: {directory}; xdg-open is not installed."
    try:
        subprocess.Popen([opener, str(directory)], close_fds=True)
    except OSError as exc:
        return f"Could not open {directory}: {exc}"
    return f"Opened {directory}."


def thunar_presets():
    from . import thunar
    return [(name, entry["label"]) for name, entry in thunar.preset_record(REPO)["presets"].items()]


def thunar_preset_preview() -> str:
    from . import thunar
    items = thunar.preset_record(REPO)["presets"]
    return " | ".join(f"{item['label']}: density {item['density']}" for item in items.values())


def apply_thunar_preset(name: str) -> str:
    from . import thunar
    try:
        target = thunar.apply_preset(str(name), Path.home(), record.effective()["palette"], root=REPO)
        return f"Applied {name} Thunar preset to {target}; restart Thunar to see changes."
    except (thunar.ThunarError, OSError, ValueError) as exc:
        return f"Thunar preset was not applied: {exc}"


def undo_thunar_preset() -> str:
    from . import thunar
    try:
        return "Thunar stylesheet restored." if thunar.undo(Path.home()) else "No Thunar preset is available to undo."
    except (thunar.ThunarError, OSError) as exc:
        return f"Thunar Undo refused safely: {exc}"


def add_thunar_bookmarks() -> str:
    from . import thunar
    try:
        path = thunar.add_standard_bookmarks(Path.home())
        return f"Standard folder bookmarks merged into {path}; existing entries were preserved."
    except (OSError, UnicodeError) as exc:
        return f"Bookmarks were not changed: {exc}"


def remove_thunar_bookmarks() -> str:
    from . import thunar
    try:
        return ("iArch folder bookmarks removed; other bookmark lines were preserved."
                if thunar.remove_standard_bookmarks(Path.home())
                else "No managed standard folder bookmarks were found.")
    except (OSError, UnicodeError) as exc:
        return f"Bookmarks were not changed: {exc}"


def thunar_hidden_status() -> str:
    from . import thunar
    return thunar.hidden_files_status()


def thunar_hidden_enabled():
    from . import thunar
    return thunar.hidden_files_enabled()


def set_thunar_hidden(enabled: bool) -> str:
    from . import thunar
    try:
        return thunar.set_hidden_files(enabled)
    except (thunar.ThunarError, OSError) as exc:
        return f"Hidden-file setting was not changed: {exc}"


def undo_thunar_hidden() -> str:
    from . import thunar
    try:
        return thunar.undo_hidden_files()
    except (thunar.ThunarError, OSError) as exc:
        return f"Hidden-file Undo failed: {exc}"


def add_thunar_action() -> str:
    from . import thunar
    try:
        path = thunar.merge_managed_action(Path.home())
        return f"Managed default-app action added to {path}; restart Thunar to reload it."
    except (thunar.ThunarError, OSError) as exc:
        return f"Action was not changed: {exc}"


def remove_thunar_action() -> str:
    from . import thunar
    try:
        return ("Managed default-app action removed; other custom actions were preserved."
                if thunar.remove_managed_action(Path.home()) else "No managed action was found.")
    except (thunar.ThunarError, OSError) as exc:
        return f"Action was not changed: {exc}"


def add_thunar_accelerator() -> str:
    from . import thunar
    try:
        path = thunar.add_managed_accelerator(Path.home())
        return f"Managed Ctrl+Alt+O shortcut added in {path}; restart Thunar to reload accelerators."
    except (thunar.ThunarError, OSError) as exc:
        return f"Shortcut was not changed: {exc}"


def remove_thunar_accelerator() -> str:
    from . import thunar
    try:
        return ("Managed shortcut removed; other accelerators were preserved."
                if thunar.remove_managed_accelerator(Path.home()) else "No managed shortcut was found.")
    except (thunar.ThunarError, OSError) as exc:
        return f"Shortcut was not changed: {exc}"


def thunar_thumbnailer_status() -> str:
    from . import thunar
    return thunar.optional_thumbnailers()


def thunar_action_file_status() -> str:
    from . import thunar
    return thunar.custom_action_file_status(Path.home())


def shell_samples() -> str:
    """Return deterministic ASCII-safe prompt examples for the Settings preview."""
    command = [sys.executable, str(REPO / "scripts/iarch-prompt-samples.py"), "--ascii"]
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=True, timeout=3)
    except (OSError, subprocess.SubprocessError) as exc:
        return f"Prompt preview unavailable: {exc}"
    return result.stdout


def reset_shell() -> str:
    """Restore shell preference defaults through the atomic settings store."""
    from .config_store import Store
    defaults = json.loads((REPO / "data/settings.default.json").read_text(encoding="utf-8"))["shell"]
    store = Store()
    store.load()
    store.save({f"shell.{key}": value for key, value in defaults.items()})
    return "Shell preferences reset to defaults. Re-apply the fish adapter to update includes."


def apply_kitty() -> str:
    """Apply modular kitty outputs, then attempt restricted live updates over the private socket."""
    from iarch.cli import iarch_kitty_remote
    try:
        applied = _engine().apply(["kitty"], record.effective())
    except (EngineError, OSError, ValueError) as exc:
        return f"Kitty apply failed safely: {exc}"
    home = Path.home()
    colors = home / ".config/kitty/iarch/colors.conf"
    rendered = _engine().render_outputs("kitty", record.effective())
    windows = next(data.decode("utf-8") for path, data, _ in rendered if path.name == "window.conf")
    fonts = next(data.decode("utf-8") for path, data, _ in rendered if path.name == "fonts.conf")
    import re
    opacity = re.search(r"^background_opacity ([0-9.]+)$", windows, re.MULTILINE)
    font_size = re.search(r"^font_size ([0-9.]+)$", fonts, re.MULTILINE)
    if not opacity or not font_size:
        return "Kitty files were written, but live settings could not be read back; inspect the managed includes."
    messages = list(applied)
    for action, value in (("recolor", str(colors)), ("font-size", font_size.group(1)),
                          ("opacity", opacity.group(1))):
        try:
            messages.append(iarch_kitty_remote.run(action, value))
        except iarch_kitty_remote.RemoteError as exc:
            messages.append(f"Live {action} skipped: {exc}")
            break
    return "\\n".join(messages)


def terminal_preview() -> str:
    """Render a text-only preview of current kitty settings and palette colors."""
    try:
        outputs = _engine().render_outputs("kitty", record.effective())
    except (EngineError, OSError, ValueError) as exc:
        return f"Terminal preview unavailable: {exc}"
    colors = next((data.decode() for path, data, _ in outputs if path.name == "colors.conf"), "")
    return "Kitty preview uses generated modular config.\n" + colors


def reset_terminal() -> str:
    """Restore terminal settings defaults through the atomic settings store."""
    from .config_store import Store
    defaults = json.loads((REPO / "data/settings.default.json").read_text(encoding="utf-8"))["terminal"]
    store = Store(); store.load()
    store.save({f"terminal.{key}": value for key, value in defaults.items()})
    return "Terminal preferences reset. Re-apply kitty in Apps and Terminals to render them."


def undo_kitty() -> str:
    """Restore the prior kitty.conf include block within the engine's undo window."""
    try:
        return f"Restored {_engine().revert('kitty')}"
    except EngineError as exc:
        return str(exc)


def kitty_keymap() -> str:
    """Read the generated mapping source for the Terminal Settings key viewer."""
    return (REPO / "data/templates/kitty/keys.conf.in").read_text(encoding="utf-8")


def undo_shell() -> str:
    """Restore the last journaled fish adapter change within its undo window."""
    try:
        paths = _engine().undo()
        return "Restored: " + (", ".join(paths) if paths else "nothing")
    except EngineError as exc:
        return str(exc)


def revert(app: str) -> str:
    """Restore one app's previous managed bytes, reporting typed engine errors."""
    try:
        return f"Restored {_engine().revert(app)}."
    except EngineError as exc:
        return str(exc)


def __getattr__(name: str) -> Any:
    """Closed action vocabulary: no arbitrary attribute becomes an executable action."""
    for app in APP_IDS:
        if name in (f"status_{app}", f"preview_{app}", f"open_folder_{app}", f"revert_{app}"):
            action = name.split("_", 1)[0] if not name.startswith("open_folder_") else "open_config_folder"
            function = {"status": status, "preview": preview,
                        "open_config_folder": open_config_folder, "revert": revert}[action]
            return lambda function=function, app=app: function(app)
    raise AttributeError(name)
