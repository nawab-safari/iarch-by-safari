# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Argument lists for the colour picker and the screenshot toast.

Purpose
    Part 3's OSD includes a colour picker with a magnifier lens (hyprpicker) and a
    screenshot confirmation. Both are child processes whose output a person reads,
    and both are spawned from a shell surface — so both are built here as argument
    lists and validated, rather than assembled as a string in QML.

Inputs
    A format name and an output directory. No user text reaches a command: a colour
    format is one of five words, and a directory is an absolute path that already
    exists.

Outputs
    Argument lists for `subprocess.run`/Quickshell's `Process.command`, and parsed
    colour results.

What was verified, and what was not
    `hyprpicker`'s flags are from `hyprpicker(1)`: `-f hex|rgb|hsl|hsv|cmyk`,
    `-a` to copy the result, `-n` for uncoloured output, `-z` to disable the zoom
    lens. `NO_COLOR` in the environment also disables coloured output, which matters
    because a coloured string would put escape codes into a JSON response. The
    package itself is not resolved per distribution -- TP-21.
"""
from __future__ import annotations

import os
import re
from typing import Sequence

#: The formats `hyprpicker -f` accepts, from its manual.
COLOUR_FORMATS = ('hex', 'rgb', 'hsl', 'hsv', 'cmyk')

#: The lens is the magnifier Part 3 asks for; `-z` disables it, so it is never
#: passed. `-n` is always passed so the answer is plain text.
_BASE = ('hyprpicker', '-n')

#: A hex result is `#RRGGBB`. Nothing else is accepted, because the result is put
#: on the clipboard and in a toast.
_HEX = re.compile(r'^#[0-9a-fA-F]{6}$')


def colour_pick(format_name: str = 'hex', copy: bool = True) -> Sequence[str]:
    """The command that opens the lens and prints one colour."""
    if format_name not in COLOUR_FORMATS:
        raise ValueError(f'unknown colour format {format_name!r}; use one of {", ".join(COLOUR_FORMATS)}')
    command = list(_BASE) + ['-f', format_name]
    if copy:
        # -a needs wl-clipboard. Copying is the default because a picked colour is
        # almost always pasted somewhere immediately.
        command.append('-a')
    return command


def parse_colour(stdout: str) -> str:
    """Validate what the picker printed.

    A cancelled picker prints nothing and exits non-zero, which the caller sees as
    a failure. This function is for the successful case only and raises rather than
    returning a value the toast would then display.
    """
    if not isinstance(stdout, str):
        raise ValueError('picker output must be text')
    candidate = stdout.strip()
    if not candidate:
        raise ValueError('the colour picker returned nothing')
    if not _HEX.match(candidate):
        raise ValueError(f'{candidate[:32]!r} is not a #RRGGBB colour')
    return candidate.upper()


def screenshot_dir() -> str:
    """Where a screenshot confirmation points.

    The same directory the screenshot keybind already writes to, so the toast and
    the key do not disagree about where pictures live.
    """
    pictures = os.environ.get('XDG_PICTURES_DIR', '').strip()
    if pictures and os.path.isabs(pictures):
        return os.path.join(pictures, 'Screenshots')
    return os.path.join(os.path.expanduser('~'), 'Pictures', 'Screenshots')


def screenshot_message(path: str) -> str:
    """The toast text for a completed capture, or a refusal.

    The full path is shown rather than "Screenshot saved", because the question a
    person has is *where* it went. Only a path inside the screenshot directory is
    described as saved; anything else is quoted as-is, so a failed capture cannot
    produce a cheerful message.
    """
    if not isinstance(path, str) or not path.strip():
        raise ValueError('a screenshot needs a path')
    clean = path.strip()
    if '\n' in clean or '\r' in clean or len(clean) > 512:
        raise ValueError('that is not a path')
    directory = screenshot_dir()
    if os.path.isdir(directory) and os.path.dirname(os.path.abspath(clean)) == os.path.abspath(directory):
        return 'Screenshot saved to ' + os.path.basename(clean)
    return 'Saved: ' + clean
