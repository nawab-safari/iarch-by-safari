#!/usr/bin/env bash
echo "moved to ./install.sh" >&2; exec "$(dirname -- "${BASH_SOURCE[0]}")/../install.sh" --session legacy "$@"
