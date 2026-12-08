#!/usr/bin/env python3
# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Local data for the left sidebar's panels: pictures, quotes, and the assistant.

Three subcommands, each the one thing a pure-QML surface cannot do safely:

``pictures``
    Scan one folder (default ``~/Pictures``) for the four image types this build
    decodes, and answer a JSON list. A symlink, a device, a FIFO, a file over the
    size limit, or an entry whose resolved path leaves the folder is skipped and
    counted in ``skipped`` rather than silently dropped. The scan never recurses
    through a symlink and never opens a file.

``quote``
    Read ``~/.config/iarch/quotes.txt``: one quote per line, ``text -- source`` or
    a bare line. A missing file is an empty list, not an error, because a person
    who has not written any quotes yet has not made a mistake.

``ask``
    Send one prompt to a **local** model and print its answer. The default endpoint
    is ``http://127.0.0.1:11434`` (Ollama's documented address); a non-loopback
    host is refused outright, because the one audited network call this repository
    has must not become a way to post a person's conversation to a third party.
    The request has a timeout, the key never enters a log line, and nothing is sent
    unless this command is run.

Every reader is read-only. ``ask`` is the only one that talks to anything, and it
prints what it would do under ``--dry-run``.

Usage
    python3 iarch/cli/shell_local_panels.py pictures --json
    python3 iarch/cli/shell_local_panels.py quote --json
    python3 iarch/cli/shell_local_panels.py ask --model llama3 "why is the sky blue"
"""
from __future__ import annotations

import argparse
import json
import os
import stat
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from iarch.lib import configstore  # noqa: E402

#: The four types the panel can draw. WebP is included because every wallpaper this
#: repository generates is one, and a person's chosen wallpapers live here too.
PICTURE_TYPES = frozenset({".png", ".jpg", ".jpeg", ".webp"})
MAX_PICTURES = 60
MAX_PICTURE_BYTES = 24 * 1024 * 1024
MAX_QUOTE_FILE = 256 * 1024
MAX_QUOTE_LINES = 200
#: Ollama's documented default. Nothing else is reachable without ``--host``, and a
#: non-loopback host is refused below.
DEFAULT_HOST = "http://127.0.0.1:11434"
DEFAULT_TIMEOUT = 60.0
#: A prompt longer than this is refused rather than truncated: half a question gets
#: an answer to a question nobody asked.
MAX_PROMPT = 4000


class PanelError(RuntimeError):
    """A local panel request that cannot be answered, in words."""


def pictures_root(env=None) -> Path:
    """The folder scanned by default: ``~/Pictures``, honouring ``XDG_PICTURES_DIR``."""
    home = configstore.home_dir(env)
    configured = (env or os.environ).get("XDG_PICTURES_DIR")
    if configured:
        candidate = Path(configured).expanduser()
        if candidate.is_absolute():
            return candidate
    return home / "Pictures"


def scan_pictures(directory=None, *, env=None, limit: int = MAX_PICTURES,
                  depth: int = 1, subfolders: int = 12) -> Dict[str, object]:
    """Every drawable picture under one folder, to a bounded depth.

    ``depth=1`` reads the folder itself. ``depth=2`` also reads its immediate
    subfolders, each named as its own category, which is how a person's
    ``~/Pictures`` is usually arranged (``Wallpapers/``, ``Screenshots/``). The walk
    is bounded twice — ``subfolders`` folders and ``limit`` pictures — so pointing
    this at a home directory produces a list, not a minute of disk work.
    """
    folder = Path(directory) if directory else pictures_root(env)
    result: Dict[str, object] = {"directory": str(folder), "available": False,
                                 "pictures": [], "skipped": 0, "reason": ""}
    try:
        if not folder.is_dir():
            result["reason"] = f"{folder} is not a folder"
            return result
        # A folder that is itself a symlink is followed once, deliberately: the
        # person named it. Entries inside are never followed.
        resolved_root = folder.resolve(strict=True)
    except OSError as exc:
        result["reason"] = f"{folder} cannot be read: {exc.strerror or exc}"
        return result
    result["available"] = True
    found: List[dict] = []
    skipped = 0
    try:
        entries = sorted(folder.iterdir(), key=lambda path: path.name.lower())
    except OSError as exc:
        result["reason"] = f"{folder} cannot be listed: {exc.strerror or exc}"
        result["available"] = False
        return result
    work: List[tuple] = [(entry, folder.name) for entry in entries]
    if depth > 1:
        extra = 0
        for entry in entries:
            if extra >= subfolders:
                break
            try:
                info = entry.lstat()
            except OSError:
                continue
            if not stat.S_ISDIR(info.st_mode):
                continue
            extra += 1
            try:
                children = sorted(entry.iterdir(), key=lambda path: path.name.lower())
            except OSError:
                skipped += 1
                continue
            work.extend((child, entry.name) for child in children)
    for entry, category in work:
        if len(found) >= limit:
            break
        try:
            info = entry.lstat()
        except OSError:
            skipped += 1
            continue
        # lstat, so a symlink is seen as a symlink rather than as what it points at.
        # A folder is not a refusal: at depth 2 it is read as a category, and at
        # depth 1 it is simply not something this panel draws.
        if stat.S_ISDIR(info.st_mode):
            continue
        if not stat.S_ISREG(info.st_mode):
            skipped += 1
            continue
        if entry.suffix.lower() not in PICTURE_TYPES:
            skipped += 1
            continue
        if info.st_size > MAX_PICTURE_BYTES:
            skipped += 1
            continue
        try:
            resolved = entry.resolve(strict=True)
            resolved.relative_to(resolved_root)
        except (OSError, ValueError):
            skipped += 1
            continue
        found.append({"name": entry.name, "path": str(resolved),
                      "category": category, "size": info.st_size})
    # Two levels at most, and each subfolder is its own category: that is what the
    # PDF's "categorised list" means for a folder arranged the way a folder is.
    # Recursing further would walk a home directory from one panel.
    result["pictures"] = found
    result["skipped"] = skipped
    return result


def quotes_path(env=None) -> Path:
    return configstore.config_dir(env) / "quotes.txt"


def read_quotes(path=None, *, env=None, limit: int = MAX_QUOTE_LINES) -> List[dict]:
    """Parse the quote file: ``text`` or ``text -- source`` per line, bounded."""
    target = Path(path) if path else quotes_path(env)
    if not target.is_file():
        return []
    try:
        if target.stat().st_size > MAX_QUOTE_FILE:
            raise PanelError(f"{target} is larger than {MAX_QUOTE_FILE} bytes")
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise PanelError(f"{target} cannot be read: {exc.strerror or exc}") from exc
    out: List[dict] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        # A line that opens with the separator has a source and nothing to read.
        if stripped.startswith("--"):
            continue
        body, _, source = stripped.partition(" -- ")
        body = body.strip()
        if not body:
            continue
        out.append({"text": body, "source": source.strip()})
        if len(out) >= limit:
            break
    return out


def _loopback(host: str) -> bool:
    """True only for the loopback addresses, so a request cannot leave this machine."""
    from urllib.parse import urlsplit
    parts = urlsplit(host)
    if parts.scheme not in ("http", "https"):
        return False
    name = (parts.hostname or "").lower()
    return name in ("127.0.0.1", "localhost", "::1")


def ask(prompt: str, *, model: str = "llama3", host: str = DEFAULT_HOST,
        timeout: float = DEFAULT_TIMEOUT, dry_run: bool = False,
        opener=None) -> Dict[str, object]:
    """One prompt, one local answer. Raises ``PanelError`` with a readable reason."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise PanelError("an empty prompt is not sent")
    if len(prompt) > MAX_PROMPT:
        raise PanelError(f"the prompt is longer than {MAX_PROMPT} characters")
    if not isinstance(model, str) or not model or len(model) > 100:
        raise PanelError("invalid model name")
    if not _loopback(host):
        raise PanelError("only a loopback provider is allowed; set a local model instead")
    url = host.rstrip("/") + "/api/generate"
    body = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8")
    request = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
    if dry_run:
        # The prompt is deliberately absent from the summary: a dry run is printed
        # in front of people and pasted into issues.
        return {"sent": False, "url": url, "model": model, "bytes": len(body),
                "prompt_length": len(prompt)}
    send = opener.open if opener is not None else urllib.request.urlopen
    try:
        with send(request, timeout=timeout) as response:
            raw = response.read(4 * 1024 * 1024 + 1)
    except urllib.error.HTTPError as exc:
        raise PanelError(f"the provider answered HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise PanelError(f"no local provider answered at {host}: {exc.reason}") from exc
    except OSError as exc:
        raise PanelError(f"the request to {host} failed: {exc}") from exc
    if len(raw) > 4 * 1024 * 1024:
        raise PanelError("the provider's answer is larger than 4 MB")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise PanelError("the provider's answer is not JSON") from exc
    answer = payload.get("response") if isinstance(payload, dict) else None
    if not isinstance(answer, str):
        raise PanelError("the provider's answer has no response field")
    return {"sent": True, "model": model, "response": answer.strip()[:20000]}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("pictures", help="list the pictures in one folder")
    scan.add_argument("--folder", type=Path)
    scan.add_argument("--limit", type=int, default=MAX_PICTURES)
    scan.add_argument("--depth", type=int, default=1, choices=(1, 2),
                      help="1 reads the folder, 2 also reads its subfolders as categories")
    scan.add_argument("--json", action="store_true")
    quote = sub.add_parser("quote", help="read the local quote file")
    quote.add_argument("--file", type=Path)
    quote.add_argument("--json", action="store_true")
    talk = sub.add_parser("ask", help="send one prompt to a local model")
    talk.add_argument("prompt", nargs="+")
    talk.add_argument("--model", default="llama3")
    talk.add_argument("--host", default=DEFAULT_HOST)
    talk.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    talk.add_argument("--dry-run", action="store_true")
    talk.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "pictures":
            payload = scan_pictures(args.folder, limit=max(1, args.limit), depth=args.depth)
            print(json.dumps(payload, indent=2) if args.json
                  else "\n".join(item["path"] for item in payload["pictures"]))
            return 0
        if args.command == "quote":
            entries = read_quotes(args.file)
            print(json.dumps(entries, indent=2, ensure_ascii=False) if args.json
                  else "\n\n".join(entry["text"] + (" — " + entry["source"] if entry["source"] else "")
                                   for entry in entries))
            return 0
        answer = ask(" ".join(args.prompt), model=args.model, host=args.host,
                     timeout=args.timeout, dry_run=args.dry_run)
        print(json.dumps(answer, indent=2) if args.json else answer.get("response", json.dumps(answer)))
        return 0
    except PanelError as exc:
        print(f"panels: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
