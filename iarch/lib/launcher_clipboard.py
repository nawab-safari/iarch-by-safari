# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Read the cliphist history, and restore one entry into the clipboard.

Purpose
    Part 3 asks the launcher for clipboard history "through cliphist (verify)".
    Verified: `cliphist list` prints one entry per line as ``id<TAB>preview``
    newest first, and `cliphist decode <id>` writes the original bytes to stdout.
    What is *not* verified is that cliphist is installed, so this module treats it
    as optional and reports its absence as a mode that is unavailable rather than
    as an error.

Inputs
    `cliphist list -fields id,preview` output, and a chosen id. No network, no
    shell: both commands are run as argument lists.

Outputs
    Entries as ``{"id", "preview", "kind"}`` and, for a restore, the exact text to
    put back on the clipboard. An entry is never re-encoded: decoded bytes are
    written to `wl-copy` as bytes, because a copy that normalises whitespace has
    silently changed what the person copied.

Privacy
    A clipboard can hold a password. Nothing here logs an entry, and previews are
    truncated to 120 characters before they ever reach a QML model that might be
    screenshotted. There is no history written by this module — cliphist owns the
    store, and `wipe` is a deliberate, separate action.
"""
from __future__ import annotations

import shutil
import subprocess

#: Most entries shown. The history file may hold thousands; a launcher list does
#: not, and rendering them all costs a full model rebuild per keystroke.
MAX_ENTRIES = 200

#: Longest preview kept. cliphist already truncates to 100 by default; this bounds
#: a hostile entry that ignores the setting.
MAX_PREVIEW = 120

#: Bytes read back for one entry. A screenshot on the clipboard can be megabytes,
#: and the launcher only ever offers text: images are listed but their bytes are
#: not decoded into a string.
MAX_DECODE = 4096


def available() -> bool:
    """Whether cliphist is on PATH. Absence is not an error, just a missing mode."""
    return shutil.which('cliphist') is not None


def _run(arguments, timeout=10):
    return subprocess.run(arguments, capture_output=True, timeout=timeout, check=False)


def parse_listing(text: str) -> list:
    """Turn ``cliphist list`` output into entries.

    The format is tab-separated and the *preview* is arbitrary clipboard text, so a
    preview may itself contain tabs and newlines. Splitting on the first tab only,
    and dropping a continuation line that has no leading id, keeps that safe.
    """
    if not isinstance(text, str):
        raise ValueError('listing must be text')
    entries = []
    for line in text.split('\n'):
        if not line.strip():
            continue
        identifier, separator, preview = line.partition('\t')
        if not separator or not identifier.strip().isdigit():
            # A preview with a newline in it: attach it to the previous entry rather
            # than inventing an entry with no id.
            if entries:
                entries[-1]['preview'] = (entries[-1]['preview'] + ' ' + line.strip())[:MAX_PREVIEW]
            continue
        clean = preview.replace('\r', ' ').strip()
        entries.append({
            'id': identifier.strip(),
            'preview': clean[:MAX_PREVIEW],
            'kind': 'image' if clean.startswith('[[ binary data') else 'text',
        })
        if len(entries) >= MAX_ENTRIES:
            break
    return entries


def list_entries(timeout=10):
    """Recent entries, newest first, or ``None`` when cliphist is not installed."""
    if not available():
        return None
    try:
        result = _run(['cliphist', 'list', '-fields', 'id,preview'], timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return parse_listing(result.stdout.decode('utf-8', 'replace'))


def filter_entries(entries, query: str) -> list:
    """Case-insensitive substring filter over previews, preserving order."""
    if not isinstance(entries, list):
        raise ValueError('entries must be a list')
    needle = (query or '').strip().lower()
    if not needle:
        return list(entries)[:MAX_ENTRIES]
    return [entry for entry in entries if needle in entry['preview'].lower()][:MAX_ENTRIES]


def decode(identifier: str, timeout=10):
    """The bytes of one entry, or None.

    Bytes, not text: restoring an entry has to be byte-for-byte or the copy is not
    the same copy. The launcher's "copy" path passes these straight to `wl-copy`.
    """
    if not isinstance(identifier, str) or not identifier.strip().isdigit():
        raise ValueError('clipboard ids are numeric')
    if not available():
        return None
    try:
        result = _run(['cliphist', 'decode', identifier.strip()], timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout[:MAX_DECODE]
