# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Bounded local wallpaper library and schedule records; no shell or compositor writes."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

MAX_IMPORT = 40 * 1024 * 1024
MAX_PIXELS = 100_000_000
MAX_SLIDES = 256
MIN_INTERVAL = 60
MAX_INTERVAL = 30 * 24 * 60 * 60
OUTPUT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
FORMATS = {"PNG", "JPEG", "WEBP", "BMP", "TIFF"}

class WallpaperError(ValueError):
    pass

def library(home: Optional[Path] = None) -> Path:
    return (home or Path.home()) / ".local/share/iarch/wallpapers/library"

def _image_api():
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise WallpaperError("Pillow is required for bounded image validation and thumbnails") from exc
    return Image, ImageOps

def _atomic_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".iarch-wallpaper-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        os.link(name, path)
    except FileExistsError as exc:
        raise WallpaperError(f"destination already exists: {path.name}") from exc
    finally:
        Path(name).unlink(missing_ok=True)

def import_image(source: Path, home: Optional[Path] = None) -> Dict[str, Any]:
    """Verify and import one raster without following source symlinks or overwriting."""
    source = Path(source)
    if source.is_symlink() or not source.is_file():
        raise WallpaperError("source must be a regular, non-symlink image file")
    size = source.stat().st_size
    if size < 1 or size > MAX_IMPORT:
        raise WallpaperError(f"image must be between 1 byte and {MAX_IMPORT} bytes")
    Image, ImageOps = _image_api()
    try:
        with Image.open(source) as image:
            if image.format not in FORMATS:
                raise WallpaperError(f"unsupported image format: {image.format}")
            width, height = image.size
            image_format = image.format
            if width < 1 or height < 1 or width * height > MAX_PIXELS:
                raise WallpaperError("image dimensions exceed the 100-megapixel limit")
            image.verify()
        with Image.open(source) as image:
            image.load()
            image = ImageOps.exif_transpose(image).convert("RGB")
            digest = hashlib.sha256(source.read_bytes()).hexdigest()[:20]
            suffix = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "BMP": ".bmp", "TIFF": ".tiff"}[image_format]
            target_dir = library(home)
            target = target_dir / f"{digest}{suffix}"
            _atomic_bytes(target, source.read_bytes())
            thumb = target_dir / "thumbnails" / f"{digest}.jpg"
            preview = image.copy()
            preview.thumbnail((640, 640), Image.Resampling.LANCZOS)
            from io import BytesIO
            output = BytesIO(); preview.save(output, format="JPEG", quality=82, optimize=True)
            _atomic_bytes(thumb, output.getvalue())
    except WallpaperError:
        raise
    except Exception as exc:
        raise WallpaperError(f"image could not be verified/imported: {exc}") from exc
    return {"id": digest, "path": str(target), "thumbnail": str(thumb),
            "width": width, "height": height, "bytes": size}

def list_images(home: Optional[Path] = None) -> List[Dict[str, Any]]:
    root = library(home)
    if not root.is_dir(): return []
    rows = []
    for path in sorted(root.iterdir()):
        if path.is_file() and not path.is_symlink() and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}:
            rows.append({"id": path.stem, "path": str(path),
                         "thumbnail": str(root / "thumbnails" / f"{path.stem}.jpg"),
                         "bytes": path.stat().st_size})
    return rows

def optimize_image(image_id: str, profile: str = "balanced", home: Optional[Path] = None) -> Dict[str, Any]:
    """Create an immutable WebP derivative; the imported original is never modified."""
    limits = {"low-resource": (1920, 78), "balanced": (2560, 84), "high-quality": (3840, 90)}
    if profile not in limits: raise WallpaperError("unknown optimization profile")
    rows = {row["id"]: Path(row["path"]) for row in list_images(home)}
    source = rows.get(image_id)
    if source is None or source.is_symlink() or not source.is_file():
        raise WallpaperError("image id is not in the verified library")
    Image, ImageOps = _image_api()
    try:
        with Image.open(source) as image:
            if image.width * image.height > MAX_PIXELS: raise WallpaperError("image exceeds pixel limit")
            image.load()
            image = ImageOps.exif_transpose(image).convert("RGB")
            max_edge, quality = limits[profile]
            image.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
            from io import BytesIO
            output = BytesIO(); image.save(output, format="WEBP", quality=quality, method=4)
            target = library(home) / "optimized" / f"{image_id}-{profile}.webp"
            _atomic_bytes(target, output.getvalue())
    except WallpaperError:
        raise
    except Exception as exc:
        raise WallpaperError(f"optimization failed: {exc}") from exc
    return {"id": image_id, "profile": profile, "path": str(target),
            "width": image.width, "height": image.height, "bytes": target.stat().st_size}

def assign(output: str, image_id: str, home: Optional[Path] = None) -> Path:
    if not OUTPUT.fullmatch(output): raise WallpaperError("invalid output identifier")
    rows = {row["id"] for row in list_images(home)}
    if image_id not in rows: raise WallpaperError("image id is not in the verified library")
    path = (home or Path.home()) / ".config/iarch/wallpaper-assignments.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"version": 1, "outputs": {}}
    if data.get("version") != 1 or not isinstance(data.get("outputs"), dict):
        raise WallpaperError("assignment record is malformed")
    data["outputs"][output] = image_id
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)
    return path

def save_slideshow(name: str, image_ids: Sequence[str], interval: int,
                   home: Optional[Path] = None) -> Path:
    if not OUTPUT.fullmatch(name): raise WallpaperError("invalid slideshow name")
    if type(interval) is not int or not MIN_INTERVAL <= interval <= MAX_INTERVAL:
        raise WallpaperError(f"interval must be {MIN_INTERVAL} to {MAX_INTERVAL} seconds")
    if not image_ids or len(image_ids) > MAX_SLIDES or len(set(image_ids)) != len(image_ids):
        raise WallpaperError("slideshow needs 1–256 unique library image ids")
    available = {row["id"] for row in list_images(home)}
    if set(image_ids) - available: raise WallpaperError("slideshow references an image outside the library")
    root = (home or Path.home()) / ".config/iarch/wallpaper-slideshows"
    path = root / f"{name}.json"
    if path.exists(): raise WallpaperError("slideshow already exists")
    payload = {"version": 1, "name": name, "interval_seconds": interval,
               "images": list(image_ids)}
    _atomic_bytes(path, (json.dumps(payload, indent=2) + "\n").encode())
    return path

def save_time_schedule(name: str, slots: Dict[str, str], home: Optional[Path] = None) -> Path:
    """Persist a validated local-time schedule; it never applies wallpapers itself.

    Times use 24-hour HH:MM local clock. The schedule is deliberately data-only so a
    desktop integration can consume it without granting this library daemon ownership.
    """
    if not OUTPUT.fullmatch(name): raise WallpaperError("invalid schedule name")
    if not isinstance(slots, dict) or not 1 <= len(slots) <= 24:
        raise WallpaperError("schedule must contain 1–24 time slots")
    available = {row["id"] for row in list_images(home)}
    normalized = {}
    for clock, image_id in slots.items():
        if not isinstance(clock, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", clock):
            raise WallpaperError(f"invalid local time: {clock!r}")
        if not isinstance(image_id, str) or image_id not in available:
            raise WallpaperError("schedule references an image outside the library")
        normalized[clock] = image_id
    path = (home or Path.home()) / ".config/iarch/wallpaper-schedules" / f"{name}.json"
    if path.exists(): raise WallpaperError("schedule already exists")
    payload = {"version": 1, "name": name, "timezone": "local", "slots": dict(sorted(normalized.items()))}
    _atomic_bytes(path, (json.dumps(payload, indent=2) + "\n").encode())
    return path

def schedule_file(name: str, home: Optional[Path] = None) -> Path:
    if not OUTPUT.fullmatch(name): raise WallpaperError("invalid schedule name")
    return (home or Path.home()) / ".config/iarch/wallpaper-schedules" / f"{name}.json"

def scheduled_image(schedule: Path, *, now=None, home: Optional[Path] = None) -> str:
    """Resolve the most recent local-time slot, wrapping across midnight."""
    from datetime import datetime
    moment = now or datetime.now().astimezone()
    try:
        data = json.loads(Path(schedule).read_text(encoding="utf-8"))
        if data.get("version") != 1 or data.get("timezone") != "local" or not isinstance(data.get("slots"), dict):
            raise ValueError("invalid schedule shape")
        entries = [(datetime.strptime(clock, "%H:%M").time(), image) for clock, image in data["slots"].items()]
        if not entries: raise ValueError("empty schedule")
        available = {row["id"] for row in list_images(home)}
        if any(image not in available for _, image in entries): raise ValueError("schedule contains missing library image")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise WallpaperError(f"cannot read schedule: {exc}") from exc
    current = moment.timetz().replace(tzinfo=None)
    eligible = [(clock, image) for clock, image in entries if clock <= current]
    return max(eligible, key=lambda pair: pair[0])[1] if eligible else max(entries, key=lambda pair: pair[0])[1]

def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    imp = sub.add_parser("import"); imp.add_argument("image", type=Path)
    sub.add_parser("list")
    opt = sub.add_parser("optimize"); opt.add_argument("image_id"); opt.add_argument("--profile", choices=("low-resource", "balanced", "high-quality"), default="balanced")
    ass = sub.add_parser("assign"); ass.add_argument("output"); ass.add_argument("image_id")
    show = sub.add_parser("slideshow"); show.add_argument("name"); show.add_argument("--interval", type=int, required=True); show.add_argument("image_ids", nargs="+")
    schedule = sub.add_parser("schedule"); schedule.add_argument("name"); schedule.add_argument("--slots", required=True, help='JSON object, e.g. \'{"07:00":"id1","19:00":"id2"}\'')
    args = parser.parse_args(argv)
    try:
        if args.command == "import": print(json.dumps(import_image(args.image), indent=2))
        elif args.command == "list": print(json.dumps(list_images(), indent=2))
        elif args.command == "optimize": print(json.dumps(optimize_image(args.image_id, args.profile), indent=2))
        elif args.command == "assign": print(assign(args.output, args.image_id))
        elif args.command == "slideshow": print(save_slideshow(args.name, args.image_ids, args.interval))
        else:
            slots = json.loads(args.slots)
            print(save_time_schedule(args.name, slots))
    except (WallpaperError, OSError, ValueError) as exc:
        parser.exit(2, f"iarch-wallpaper: {exc}\n")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
