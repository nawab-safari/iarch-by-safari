# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Crash/critical diagnostics for the GTK Settings process.

The module stays importable without GTK. Install hooks only after the runtime is checked;
all failures are also written to stderr so a display-less invocation still leaves evidence.
"""
from __future__ import annotations

import logging
import os
import sys
import threading
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional, Sequence, Type

from . import gtkenv, version

LOG = logging.getLogger("iarch_settings.diagnostics")
LOG_PATH = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "iarch/settings-error.log"

class Diagnostics:
    def __init__(self, *, debug: bool = False, parent: Optional[Callable[[], Any]] = None) -> None:
        self.debug = debug
        self.parent = parent or (lambda: None)
        self._prior_excepthook = sys.excepthook
        self._prior_thread_hook = getattr(threading, "excepthook", None)
        self._last_critical = 0.0
        self._last_details = ""
        self._glib_handlers = []

    def _versions(self) -> str:
        try:
            app_version = version.read_version()
        except Exception as error:
            app_version = f"unknown ({error})"
        return f"Application: {app_version}\nToolkit: {gtkenv.describe()}"

    def record(self, title: str, details: str) -> str:
        timestamp = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
        block = (f"\n{'=' * 78}\nTimestamp: {timestamp}\n{title}\n"
                 f"{self._versions()}\n\n{details.rstrip()}\n")
        try:
            LOG_PATH.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            os.chmod(LOG_PATH.parent, 0o700)
            flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(LOG_PATH, flags, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as stream:
                stream.write(block)
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(LOG_PATH, 0o600)
        except OSError as error:
            print(f"iarch-settings: could not write {LOG_PATH}: {error}", file=sys.stderr)
        if self.debug:
            print(block, file=sys.stderr, flush=True)
        self._last_details = block
        return block

    def exception_hook(self, exc_type: Type[BaseException], exc: BaseException,
                       tb: Any) -> None:
        if issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
            self._prior_excepthook(exc_type, exc, tb)
            return
        details = "".join(traceback.format_exception(exc_type, exc, tb))
        self.record("Uncaught Python exception", details)
        self._present("Settings action failed", str(exc),
                      "The application is still open. Copy the details or open the log, then "
                      "retry only after addressing the cause.")

    def thread_hook(self, args: Any) -> None:
        details = "".join(traceback.format_exception(args.exc_type, args.exc_value,
                                                    args.exc_traceback))
        self.record(f"Uncaught exception in thread {args.thread.name!r}", details)
        self._present("Background task failed", str(args.exc_value),
                      "The application remains open. Copy the details or open the log.")

    def glib_critical(self, domain: Optional[str], level: Any, message: str,
                      _user_data: Any = None) -> None:
        text = f"GLib critical in {domain or 'default'}: {message}"
        self.record("GLib/Gtk critical message", text)
        now = time.monotonic()
        if now - self._last_critical > 5.0:
            self._last_critical = now
            self._present("GTK reported a critical error", text,
                          "The window was left open. Copy details or open the diagnostic log.")

    def install(self) -> None:
        sys.excepthook = self.exception_hook
        if hasattr(threading, "excepthook"):
            threading.excepthook = self.thread_hook
        if gtkenv.GLib is not None:
            critical = gtkenv.GLib.LogLevelFlags.LEVEL_CRITICAL
            for domain in ("Gtk", "Adwaita", "GLib-GObject", "GLib"):
                try:
                    ident = gtkenv.GLib.log_set_handler(domain, critical, self.glib_critical)
                    self._glib_handlers.append((domain, ident))
                except Exception:
                    LOG.debug("Could not install GLib log handler for %s", domain, exc_info=True)

    def _present(self, heading: str, cause: str, next_step: str) -> None:
        if not gtkenv.available() or gtkenv.GLib is None or gtkenv.Adw is None:
            print(f"iarch-settings: {heading}: {cause}. {next_step} Log: {LOG_PATH}",
                  file=sys.stderr, flush=True)
            return
        def show() -> bool:
            try:
                dialog = gtkenv.Adw.AlertDialog.new(heading,
                    f"What failed: {cause or 'The application encountered an unexpected error.'}\n\n"
                    f"Likely cause: a settings action, GTK component, or desktop service returned an error.\n\n"
                    f"Next step: {next_step}\n\nLog: {LOG_PATH}")
                dialog.add_response("copy-details", "Copy details")
                dialog.add_response("open-log", "Open log")
                dialog.add_response("close", "Close")
                dialog.set_default_response("close")
                dialog.set_close_response("close")
                def chosen(_dialog: Any, response: str) -> None:
                    try:
                        if response == "copy-details":
                            display = gtkenv.Gdk.Display.get_default()
                            if display is not None:
                                display.get_clipboard().set(self._last_details or str(cause))
                        elif response == "open-log":
                            uri = LOG_PATH.as_uri()
                            gtkenv.Gio.AppInfo.launch_default_for_uri(uri, None)
                    except Exception:
                        LOG.exception("Error dialog action failed")
                dialog.choose(self.parent(), None, chosen)
            except Exception:
                LOG.exception("Could not show GTK diagnostics dialog")
                print(f"iarch-settings: {heading}: {cause}. Log: {LOG_PATH}", file=sys.stderr)
            return False
        try:
            gtkenv.GLib.idle_add(show)
        except Exception:
            show()


def settings_report() -> dict:
    """Read-only diagnostics for CLI doctor; this never imports or installs packages."""
    import importlib.util
    import shutil
    import subprocess
    import platform
    from . import paths

    distro = "unknown"
    try:
        for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
            if line.startswith("ID="):
                distro = line.split("=", 1)[1].strip('"').lower()
                break
    except OSError:
        pass
    package_sets = {
        "arch": ["python-gobject", "gtk4", "libadwaita", "adwaita-icon-theme",
                 "noto-fonts", "noto-fonts-cjk", "noto-fonts-extra"],
        "fedora": ["python3-gobject", "gtk4", "libadwaita", "adwaita-icon-theme",
                   "google-noto-sans-fonts", "google-noto-sans-cjk-fonts",
                   "google-noto-naskh-arabic-fonts", "google-noto-nastaliq-urdu-fonts"],
    }
    packages = package_sets.get(distro, [])
    available = gtkenv.available()
    icon_theme = "unknown"
    if available and gtkenv.Gtk is not None:
        try:
            settings = gtkenv.Gtk.Settings.get_default()
            icon_theme = str(settings.get_property("gtk-icon-theme-name") or "unknown")
        except Exception as exc:
            icon_theme = f"unavailable: {exc}"
    font = "unknown"
    fc_match = shutil.which("fc-match")
    if fc_match:
        try:
            result = subprocess.run([fc_match, "Noto Sans", "--format", "%{family}"],
                                    capture_output=True, text=True, timeout=3, check=False)
            font = result.stdout.strip() if result.returncode == 0 else "not resolved"
        except (OSError, subprocess.SubprocessError):
            font = "probe failed"
    missing_typelibs = list(gtkenv.missing())
    if importlib.util.find_spec("gi") is None and "PyGObject (Arch: python-gobject, Fedora: python3-gobject)" not in missing_typelibs:
        missing_typelibs.insert(0, "PyGObject (Arch: python-gobject, Fedora: python3-gobject)")
    return {
        "application_version": version.read_version(paths.repo_root()),
        "python": platform.python_version(), "distribution": distro,
        "pygobject": importlib.util.find_spec("gi") is not None,
        "gtk4_libadwaita_typelibs": available, "missing": missing_typelibs,
        "icon_theme": icon_theme, "noto_sans_font_match": font,
        "install_packages": sorted(packages),
        "verified_package_sets": {name: sorted(items) for name, items in package_sets.items()},
    }
