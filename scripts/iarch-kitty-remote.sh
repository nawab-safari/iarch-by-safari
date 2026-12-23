#!/usr/bin/env bash
# Copyright (C) 2026 Safari — GPL-3.0-or-later
# Restricted helper; Python validates the local socket and allowlisted command.
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(dirname -- "$here")"
exec python3 "$root/iarch/cli/iarch_kitty_remote.py" "$@"
