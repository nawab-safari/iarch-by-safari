#!/usr/bin/env bash
# Copyright (C) 2026 Safari — GPL-3.0-or-later
# Compatibility entry point for the pre-v4 installer name.
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
if [[ ! -r "$SCRIPT_DIR/install.sh" ]]; then
    echo "ERROR: install.sh is missing; this checkout is incomplete." >&2
    exit 1
fi
printf 'Note: the pre-v4 installer is retired; forwarding to ./install.sh.\n' >&2
exec bash "$SCRIPT_DIR/install.sh" "$@"
