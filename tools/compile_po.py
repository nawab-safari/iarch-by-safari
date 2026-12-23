#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Compile the repository's intentionally small gettext PO catalogues to MO."""
from __future__ import annotations

import argparse
import ast
import os
import struct
import tempfile
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "iarch/settings-app/po"


def parse(path: Path) -> Dict[str, str]:
    """Parse the single-line msgid/msgstr subset used by these maintained catalogues."""
    entries: Dict[str, str] = {}
    msgid = msgstr = None
    current = None
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("msgid "):
            if msgid is not None and msgstr is not None:
                if msgid in entries:
                    raise ValueError(f"{path}:{number}: duplicate msgid {msgid!r}")
                entries[msgid] = msgstr
            msgid = ast.literal_eval(line[6:])
            msgstr, current = None, "id"
        elif line.startswith("msgstr "):
            if msgid is None:
                raise ValueError(f"{path}:{number}: msgstr without msgid")
            msgstr = ast.literal_eval(line[7:])
            current = "str"
        elif line.startswith('"') and current:
            fragment = ast.literal_eval(line)
            if current == "id":
                msgid += fragment
            else:
                msgstr += fragment
        else:
            raise ValueError(f"{path}:{number}: unsupported PO syntax")
    if msgid is not None and msgstr is not None:
        entries[msgid] = msgstr
    if "" not in entries or not entries[""]:
        raise ValueError(f"{path}: catalogue header is missing")
    return entries


def encode(entries: Dict[str, str]) -> bytes:
    """Write a GNU MO file with UTF-8 originals and translations."""
    pairs = sorted((k.encode("utf-8"), v.encode("utf-8")) for k, v in entries.items())
    count = len(pairs)
    original_table = 28
    translated_table = original_table + 8 * count
    pool = translated_table + 8 * count
    originals = bytearray()
    translations = bytearray()
    odesc, tdesc = [], []
    for original, translation in pairs:
        odesc.append((len(original), pool + len(originals)))
        originals.extend(original + b"\0")
    trans_pool = pool + len(originals)
    for _original, translation in pairs:
        tdesc.append((len(translation), trans_pool + len(translations)))
        translations.extend(translation + b"\0")
    header = struct.pack("<7I", 0x950412DE, 0, count, original_table,
                         translated_table, 0, 0)
    tables = b"".join(struct.pack("<2I", *item) for item in odesc + tdesc)
    return header + tables + bytes(originals) + bytes(translations)


def compile_all(directory: Path = DEFAULT) -> List[Path]:
    output = []
    for po in sorted(directory.glob("*/LC_MESSAGES/*.po")):
        target = po.with_suffix(".mo")
        target.parent.mkdir(parents=True, exist_ok=True)
        data = encode(parse(po))
        fd, temp = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, target)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)
        output.append(target)
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if compiled catalogues are stale")
    args = parser.parse_args()
    changed = []
    for po in sorted(DEFAULT.glob("*/LC_MESSAGES/*.po")):
        target = po.with_suffix(".mo")
        expected = encode(parse(po))
        if not target.is_file() or target.read_bytes() != expected:
            changed.append(target)
            if not args.check:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(expected)
    if changed and args.check:
        print("stale catalogues: " + ", ".join(str(p.relative_to(ROOT)) for p in changed))
        return 1
    print(f"compiled {len(list(DEFAULT.glob('*/LC_MESSAGES/*.po')))} catalogue(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
