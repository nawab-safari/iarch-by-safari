#!/usr/bin/env bash
# Copyright (C) 2026 Safari — GPL-3.0-or-later
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m iarch.cli.wallpaper_scheduler "$@"
