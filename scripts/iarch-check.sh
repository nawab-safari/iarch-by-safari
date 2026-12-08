#!/usr/bin/env bash
# Copyright (C) 2026 Safari — GPL-3.0-or-later
# Answer "did the install work on this machine" with facts, read-only, no sudo.
#
# Usage: scripts/iarch-check.sh [--json] [--quiet] [--help]
#
# Why this exists
# ---------------
# The repository had a health check for the Noctalia profile (iarch-healthcheck), a
# read-only hardware report (tools/preflight.py) and a doctor with two subcommands
# (iarch-doctor), and none of them answered the question a person has after an
# install: *is the desktop this checkout describes actually here?* You had to know
# which of the three to run, and each of them spoke about a different half.
#
# This is the one command to run first: it looks at what is installed, whether the
# six Dynamic theme packs are present and valid, whether their sounds are in
# format, whether the shell is linked, and what is missing for the session to
# start -- then prints one line per finding and an exit status. `--json` prints the
# same findings for a bug report.
#
# What it never does
# ------------------
# It writes nothing, installs nothing, starts nothing, and needs no root. Reading a
# file and asking a command for its version is the whole of it, which is what makes
# it safe to run on a machine you are still deciding to change. A missing tool is a
# finding with the command that would fix it, not a failure of this script.
#
# Exit status: 0 when nothing failed, 1 when at least one check failed, 2 when the
# checkout this launcher belongs to cannot be found (nothing could be checked).
set -uo pipefail

here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
root="$(dirname -- "$here")"
cli="$root/tools/iarch_check.py"
repo_env="${IARCH_REPO:-}"

JSON=0
QUIET=0
for argument in "$@"; do
    case "$argument" in
        --json) JSON=1 ;;
        --quiet|-q) QUIET=1 ;;
        --help|-h)
            sed -n '2,28p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
            exit 0 ;;
        *)
            printf 'Error: unknown argument %s (try --help).\n' "$argument" >&2
            exit 2 ;;
    esac
done

if [ ! -f "$cli" ]; then
    printf 'Error: %s is missing, so this launcher is not in the checkout it came from.\n' "$cli" >&2
    exit 2
fi
if ! command -v python3 >/dev/null 2>&1; then
    printf 'Error: python3 is not on PATH, so the checks cannot run.\n' >&2
    exit 2
fi

arguments=(--repo "$root")
[ "$JSON" -eq 1 ] && arguments+=(--json)
[ "$QUIET" -eq 1 ] && arguments+=(--quiet)
if [ -n "$repo_env" ]; then
    arguments=(--repo "$repo_env" "${arguments[@]:2}")
fi

exec python3 "$cli" "${arguments[@]}"
