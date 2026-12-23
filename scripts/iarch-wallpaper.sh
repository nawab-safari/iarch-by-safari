#!/usr/bin/env bash
# Copyright (C) 2026 Safari — GPL-3.0-or-later
set -euo pipefail
repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
exec python3 "$repo/iarch/cli/wallpaper_library.py" "$@"
