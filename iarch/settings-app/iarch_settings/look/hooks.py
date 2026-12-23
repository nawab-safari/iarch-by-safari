# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Argument-list validators and reload/verification hooks for manifest deployments."""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Mapping

from .errors import EngineError


class ManifestHooks:
    """Run manifest hooks without shell parsing and with bounded timeouts."""

    def _validate_bytes(self, manifest: Mapping[str, Any], target: Path, data: bytes) -> None:
        argv = manifest.get("validate")
        if argv is None:
            return
        if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv):
            raise EngineError("manifest validate must be a non-empty argv list")
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".iarch-look-check-", suffix=target.suffix,
                                         dir=target.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
            args = [x.replace("{target}", temporary) for x in argv]
            try:
                result = self.runner(args, check=False, capture_output=True, text=True, timeout=20)
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise EngineError(f"validator could not run: {exc}") from exc
            if result.returncode:
                raise EngineError(f"validator refused proposed output for {target}: "
                                  f"{(result.stderr or result.stdout).strip()[:400]}")
        finally:
            Path(temporary).unlink(missing_ok=True)

    def _reload(self, manifest: Mapping[str, Any]) -> None:
        argv = manifest.get("reload")
        if argv is None:
            return
        if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv):
            raise EngineError("manifest reload must be a non-empty argv list")
        try:
            result = self.runner(argv, check=False, capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise EngineError(f"reload hook could not run: {exc}") from exc
        if result.returncode:
            raise EngineError(f"reload hook failed: {(result.stderr or result.stdout).strip()[:400]}")

    def _verify(self, manifest: Mapping[str, Any], target: Path) -> None:
        """Run an optional post-reload readback hook as argv, never through a shell."""
        argv = manifest.get("verify")
        if argv is None:
            return
        if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv):
            raise EngineError("manifest verify must be a non-empty argv list")
        args = [x.replace("{target}", str(target)) for x in argv]
        try:
            result = self.runner(args, check=False, capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise EngineError(f"verification hook could not run: {exc}") from exc
        if result.returncode:
            raise EngineError(f"verification failed for {target}: "
                              f"{(result.stderr or result.stdout).strip()[:400]}")
