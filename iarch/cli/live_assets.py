# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Bounded, argv-only video ingest and low-resource transcode for live wallpapers."""
from __future__ import annotations
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Sequence

MAX_SOURCE = 250 * 1024 * 1024
MAX_OUTPUT = 250 * 1024 * 1024
MAX_DURATION = 600.0
MAX_WIDTH, MAX_HEIGHT = 3840, 2160

class VideoAssetError(ValueError):
    pass

def _run(argv: Sequence[str], timeout: float = 30.0):
    return subprocess.run(list(argv), capture_output=True, text=True, timeout=timeout,
                          check=False, shell=False)

def _probe(path: Path, run: Callable[[Sequence[str]], Any]) -> Dict[str, Any]:
    result = run(("ffprobe", "-v", "error", "-show_entries",
                  "format=duration:stream=codec_type,codec_name,width,height",
                  "-of", "json", str(path)))
    if result.returncode:
        raise VideoAssetError("ffprobe could not verify the video")
    try:
        data = json.loads(result.stdout)
        video = [stream for stream in data["streams"] if stream.get("codec_type") == "video"]
        duration = float(data["format"]["duration"])
        if len(video) != 1 or not 0 < duration <= MAX_DURATION:
            raise ValueError("video must contain exactly one video stream and be at most ten minutes")
        stream = video[0]
        width, height = int(stream["width"]), int(stream["height"])
        if not 1 <= width <= MAX_WIDTH or not 1 <= height <= MAX_HEIGHT:
            raise ValueError("video dimensions exceed 3840 by 2160")
        if stream.get("codec_name") not in {"h264", "vp9", "av1", "hevc", "mpeg4"}:
            raise ValueError("video codec is not in the supported decode allowlist")
        return {"duration": duration, "width": width, "height": height,
                "codec": stream["codec_name"]}
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise VideoAssetError(f"video metadata is invalid: {exc}") from exc

def import_video(source: Path, home: Optional[Path] = None,
                 run: Callable[[Sequence[str]], Any] = _run) -> Dict[str, Any]:
    """Probe, constrain, and transcode a video to a bounded 1080p VP9 WebM derivative.

    The input is never changed. All external tools are invoked with fixed argv and timeouts;
    videos are kept separate from the still-image library, and no compositor is contacted.
    """
    source = Path(source)
    if source.is_symlink() or not source.is_file():
        raise VideoAssetError("source must be a regular, non-symlink video file")
    if source.stat().st_size < 1 or source.stat().st_size > MAX_SOURCE:
        raise VideoAssetError(f"video must be between 1 byte and {MAX_SOURCE} bytes")
    if not shutil.which("ffprobe") or not shutil.which("ffmpeg"):
        raise VideoAssetError("ffmpeg and ffprobe are required for video ingest")
    metadata = _probe(source.resolve(), run)
    hasher = hashlib.sha256()
    with source.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    digest = hasher.hexdigest()[:24]
    root = (home or Path.home()) / ".local/share/iarch/wallpapers/live-videos"
    root.mkdir(parents=True, exist_ok=True)
    target = root / f"{digest}.webm"
    if target.exists() or target.is_symlink():
        raise VideoAssetError("this video is already imported")
    with tempfile.TemporaryDirectory(prefix=".iarch-video-", dir=root) as tempdir:
        temp = Path(tempdir) / "optimized.webm"
        width = min(1920, metadata["width"])
        height = min(1080, metadata["height"])
        # even dimensions avoid chroma-subsampling encoder errors
        width -= width % 2
        height -= height % 2
        vf = f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2"
        result = run(("ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source.resolve()),
                      "-map", "0:v:0", "-an", "-sn", "-dn", "-t", str(MAX_DURATION),
                      "-vf", vf, "-c:v", "libvpx-vp9", "-deadline", "realtime",
                      "-cpu-used", "6", "-threads", "2", "-b:v", "2M", "-maxrate", "2M",
                      "-bufsize", "4M", str(temp)), timeout=180.0)
        if result.returncode or not temp.is_file():
            raise VideoAssetError((getattr(result, "stderr", "") or "ffmpeg transcode failed").strip())
        if temp.stat().st_size < 1 or temp.stat().st_size > MAX_OUTPUT:
            raise VideoAssetError("optimized video exceeds the 250 MiB output limit")
        _probe(temp, run)
        # hard-link commits atomically and will not overwrite a concurrent import
        try:
            target.hardlink_to(temp)
        except FileExistsError as exc:
            raise VideoAssetError("video was imported concurrently") from exc
    return {"id": digest, "path": str(target), **metadata, "bytes": target.stat().st_size,
            "profile": "low-resource-vp9-1080p"}
