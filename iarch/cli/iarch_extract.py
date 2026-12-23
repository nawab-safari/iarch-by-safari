#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Safely unpack ZIP and tar archives into a new sibling directory.

Inputs are one local archive path; output is a newly created directory in the current
working directory. The implementation rejects traversal, links, special files, excessive
entry counts and excessive expanded data. It does not execute archive contents.
"""
from __future__ import annotations

import argparse
import os
import stat
import tarfile
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Iterable, Tuple

MAX_ENTRIES = 10_000
MAX_EXPANDED_BYTES = 2 * 1024 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024


class ExtractError(ValueError):
    """An unsafe, unsupported or unreadable archive."""


def _member_path(name: str) -> PurePosixPath:
    if not name or "\x00" in name or "\\" in name:
        raise ExtractError("archive contains an invalid path")
    path = PurePosixPath(name)
    if not path.parts or path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise ExtractError(f"archive path escapes its destination: {name!r}")
    return path


def _copy_limited(source: BinaryIO, destination: Path, remaining: int) -> int:
    written = 0
    with destination.open("xb") as output:
        while True:
            chunk = source.read(min(CHUNK_SIZE, remaining - written + 1))
            if not chunk:
                break
            written += len(chunk)
            if written > remaining:
                raise ExtractError("archive expands beyond the 2 GiB safety limit")
            output.write(chunk)
    return written


def _zip_members(archive: zipfile.ZipFile) -> Iterable[Tuple[PurePosixPath, bool, object]]:
    infos = archive.infolist()
    if len(infos) > MAX_ENTRIES:
        raise ExtractError("archive has more than 10,000 entries")
    for info in infos:
        path = _member_path(info.filename.rstrip("/") if info.is_dir() else info.filename)
        mode = (info.external_attr >> 16) & 0xFFFF
        file_type = stat.S_IFMT(mode)
        if stat.S_ISLNK(mode) or (file_type and file_type not in (stat.S_IFREG, stat.S_IFDIR)):
            raise ExtractError(f"archive contains a link or special file: {info.filename!r}")
        yield path, info.is_dir(), info


def _extract_zip(archive: zipfile.ZipFile, stage: Path) -> None:
    used = 0
    for path, is_dir, info in _zip_members(archive):
        target = stage.joinpath(*path.parts)
        if is_dir:
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(info, "r") as source:
            used += _copy_limited(source, target, MAX_EXPANDED_BYTES - used)


def _extract_tar(archive: tarfile.TarFile, stage: Path) -> None:
    members = archive.getmembers()
    if len(members) > MAX_ENTRIES:
        raise ExtractError("archive has more than 10,000 entries")
    used = 0
    for member in members:
        path = _member_path(member.name.rstrip("/") if member.isdir() else member.name)
        if member.isdir():
            stage.joinpath(*path.parts).mkdir(parents=True, exist_ok=True)
            continue
        if not member.isfile():
            raise ExtractError(f"archive contains a link or special file: {member.name!r}")
        if member.size < 0 or member.size > MAX_EXPANDED_BYTES - used:
            raise ExtractError("archive expands beyond the 2 GiB safety limit")
        source = archive.extractfile(member)
        if source is None:
            raise ExtractError(f"cannot read archive entry: {member.name!r}")
        target = stage.joinpath(*path.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        with source:
            used += _copy_limited(source, target, MAX_EXPANDED_BYTES - used)


def extract(archive_path: Path, output_parent: Path) -> Path:
    """Validate and extract to a new directory; existing user files are never replaced."""
    archive_path = archive_path.expanduser()
    if not archive_path.is_file():
        raise ExtractError(f"not a readable regular file: {archive_path}")
    destination = output_parent / archive_path.name.rsplit(".", 1)[0]
    if destination.exists() or destination.is_symlink():
        raise ExtractError(f"destination already exists: {destination.name}")
    try:
        with tempfile.TemporaryDirectory(prefix=".iarch-extract-", dir=output_parent) as tmp:
            stage = Path(tmp) / "payload"
            stage.mkdir()
            if zipfile.is_zipfile(archive_path):
                with zipfile.ZipFile(archive_path) as archive:
                    _extract_zip(archive, stage)
            elif tarfile.is_tarfile(archive_path):
                with tarfile.open(archive_path, "r:*") as archive:
                    _extract_tar(archive, stage)
            else:
                raise ExtractError("unsupported archive; use ZIP or tar format")
            if destination.exists() or destination.is_symlink():
                raise ExtractError(f"destination appeared during extraction: {destination.name}")
            os.rename(stage, destination)
    except (OSError, zipfile.BadZipFile, tarfile.TarError) as exc:
        raise ExtractError(f"extraction failed: {exc}") from exc
    return destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="ZIP or tar archive")
    args = parser.parse_args(argv)
    try:
        result = extract(args.archive, Path.cwd())
    except ExtractError as exc:
        print(f"iarch-extract: {exc}", file=__import__("sys").stderr)
        return 2
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
