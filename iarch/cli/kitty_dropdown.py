# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Toggle a Kitty dropdown on the compositor's existing special-workspace chord.

This helper is intentionally narrow: it starts only Kitty with one fixed class, moves
only that class to one fixed named special workspace, and toggles only that workspace.
No shell is involved and no user-provided command is accepted.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from typing import Any, Callable, Mapping, Optional, Sequence

WORKSPACE = "iarch-dropdown"
WINDOW_CLASS = "iarch-dropdown"


class DropdownError(RuntimeError):
    """A required local program or compositor operation failed safely."""


def _run(runner: Callable[..., Any], argv: Sequence[str]) -> str:
    try:
        result = runner(list(argv), check=False, capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError) as exc:
        raise DropdownError(f"could not run {argv[0]}: {exc}") from exc
    if result.returncode:
        raise DropdownError((result.stderr or result.stdout or f"{argv[0]} failed").strip())
    return result.stdout or ""


def _client_address(runner: Callable[..., Any]) -> Optional[str]:
    raw = _run(runner, ["hyprctl", "-j", "clients"])
    try:
        clients = json.loads(raw)
    except ValueError as exc:
        raise DropdownError("Hyprland returned invalid client JSON") from exc
    if not isinstance(clients, list):
        raise DropdownError("Hyprland client response is not a list")
    for client in clients:
        if isinstance(client, dict) and client.get("class") == WINDOW_CLASS:
            address = client.get("address")
            if isinstance(address, str) and address.startswith("0x"):
                return address
            raise DropdownError("dropdown Kitty window has no usable compositor address")
    return None


def run(*, env: Optional[Mapping[str, str]] = None,
        runner: Callable[..., Any] = subprocess.run,
        popen: Callable[..., Any] = subprocess.Popen,
        sleeper: Callable[[float], None] = time.sleep,
        wait_seconds: float = 3.0) -> str:
    """Show or hide the dedicated Kitty window on the shared special-workspace chord."""
    path = (env or {}).get("PATH")
    hyprctl = shutil.which("hyprctl", path=path)
    kitty = shutil.which("kitty", path=path)
    if not hyprctl:
        raise DropdownError("hyprctl is not installed; dropdown was not changed")
    if not kitty:
        raise DropdownError("kitty is not installed; dropdown was not changed")

    def invoke(argv: Sequence[str], **kwargs: Any) -> Any:
        # Resolve binaries once so a modified PATH cannot redirect later commands.
        resolved = [hyprctl if argv[0] == "hyprctl" else argv[0]] + list(argv[1:])
        return runner(resolved, **kwargs)

    def command(argv: Sequence[str]) -> str:
        return _run(invoke, argv)

    address = _client_address(invoke)
    if address is None:
        try:
            popen([kitty, "--class", WINDOW_CLASS], close_fds=True, start_new_session=True)
        except OSError as exc:
            raise DropdownError(f"could not start Kitty dropdown: {exc}") from exc
        deadline = time.monotonic() + max(0.0, wait_seconds)
        while True:
            address = _client_address(invoke)
            if address:
                break
            if time.monotonic() >= deadline:
                raise DropdownError("Kitty started but its dropdown window did not appear in time")
            sleeper(0.05)
        selector = f'hl.dsp.window.move({{ workspace = "special:{WORKSPACE}", window = "class:{WINDOW_CLASS}", follow = false }})'
        command(["hyprctl", "dispatch", selector])
    toggle = f'hl.dsp.workspace.toggle_special("{WORKSPACE}")'
    command(["hyprctl", "dispatch", toggle])
    return f"Toggled Kitty dropdown on special:{WORKSPACE}."


def main(argv: Optional[Sequence[str]] = None) -> int:
    if argv:
        print("iarch-kitty-dropdown accepts no arguments", file=sys.stderr)
        return 2
    try:
        print(run())
        return 0
    except DropdownError as exc:
        print(f"iarch-kitty-dropdown: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
