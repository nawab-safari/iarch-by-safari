#!/usr/bin/env bash
# Copyright (C) 2026 Safari — GPL-3.0-or-later
# Run the iArch by Safari animation switch, which is how the desktop is told how to move.
#
# Usage: scripts/iarch-anim.sh {list,current,set,apply,speed,reduce-motion,events,status} [...]
#
# docs/MOTION.md tells a person to type `iarch-anim speed 2.0`, `iarch-anim list` and
# `iarch-anim reduce-motion`, and scripts/iarch-cycle.sh asks the same CLI for its preset
# order. `iarch-theme` had a launcher and this one did not, so every one of those names
# resolved to nothing on a machine where the repository was the only thing installed --
# the CLI worked, and no path led to it. scripts/iarch-link-cli.sh puts this on PATH
# under the bare name the documents and the cycle use.
#
# Thin and exec'ing, for the same reason as scripts/iarch-theme.sh: the exit status has
# to reach the caller untouched. `apply` exits non-zero when the compositor refused the
# payload and the previous preset was put back, and a wrapper that swallowed that would
# report a desktop that is moving the way nobody asked it to.
set -euo pipefail

here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(dirname -- "$here")"
cli="$root/iarch/cli/iarch_anim.py"

if [ ! -f "$cli" ]; then
    printf 'Error: %s is missing, so this launcher is not in the repository it came from.\n' \
        "$cli" >&2
    exit 70
fi

if ! command -v python3 >/dev/null 2>&1; then
    printf 'Error: python3 is not on PATH, so the animation switch cannot be used.\n' >&2
    exit 127
fi

exec python3 "$cli" "$@"
