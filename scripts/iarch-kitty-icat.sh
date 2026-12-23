#!/usr/bin/env bash
# Copyright (C) 2026 Safari — GPL-3.0-or-later
# Safe image preview wrapper; forwards each path as a separate argument.
set -euo pipefail
if ! command -v kitten >/dev/null 2>&1; then
  printf 'iarch-kitty-icat: kitten is not installed; no image was opened.\n' >&2
  exit 127
fi
exec kitten icat --transfer-mode=auto "$@"
