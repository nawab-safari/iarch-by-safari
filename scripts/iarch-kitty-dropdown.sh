#!/usr/bin/env bash
# Copyright (C) 2026 Safari — GPL-3.0-or-later
# Fixed, argv-only Kitty/special-workspace dropdown helper.
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(dirname -- "$here")"
exec python3 "$root/iarch/cli/kitty_dropdown.py" "$@"
