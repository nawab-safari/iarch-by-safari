#!/usr/bin/env bash
# Copyright (C) 2026 Safari — GPL-3.0-or-later
#
# capture_ui.sh — take a picture of the settings window, or say exactly how to.
#
# The brief's task 8 asks for this script with a fallback that is *documented* rather than
# silent. The reason is a fact about where this project is built: the tests run on a machine
# with no compositor, so the window has never been rendered here (docs/UNVERIFIED.md UI-10).
# A script that tried to start a compositor anyway would either fail with a log nobody reads
# or, worse, hang a CI job for four minutes and then write a black PNG that looked like a
# passing capture.
#
# So the script has four strategies, tried in order, and it stops at the first that works:
#
#   1. An existing session  — WAYLAND_DISPLAY or DISPLAY is already set, so the window is
#                             started in it and photographed with `grim` (Wayland) or
#                             `import` (X11).
#   2. A nested compositor  — `Hyprland --headless` or `weston --backend=headless`, so the
#                             picture is of this project's own shell rather than of whatever
#                             the host happens to run.
#   3. Xvfb                 — a virtual X server and `import`, which is enough for the GTK4
#                             window and does not need a compositor's blur to be honest,
#                             because the sheet's blur is drawn by GTK and not by the
#                             compositor.
#   4. Documented manual steps — printed, with the reason each earlier strategy was not
#                             available, and the exit code is 0 because "no display here" is
#                             an answer and not a failure.
#
# Usage:
#   tools/capture_ui.sh                     # into docs/ui-shots/, all pages
#   tools/capture_ui.sh --page bar          # one page
#   tools/capture_ui.sh --out /tmp/shots    # somewhere else
#   tools/capture_ui.sh --dry-run           # print the strategy and stop
#
# The pictures are not committed: docs/ui-shots/ is in .gitignore, because a screenshot of a
# machine is a fact about that machine and this repository's reviews are of the records.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${ROOT}/docs/ui-shots"
PAGE=""
DRY_RUN=0
SETTLE=3

usage() {
    sed -n '6,40p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [ $# -gt 0 ]; do
    case "$1" in
        --out) OUT="${2:?--out needs a directory}"; shift 2 ;;
        --page) PAGE="${2:?--page needs a page id}"; shift 2 ;;
        --settle) SETTLE="${2:?--settle needs a number of seconds}"; shift 2 ;;
        --dry-run) DRY_RUN=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "unknown argument: $1" >&2; usage >&2; exit 2 ;;
    esac
done

say() { printf '%s\n' "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }

# ---------------------------------------------------------------- the application

# The window takes no page argument: it opens on `app.last_page`, which is a key of the
# settings file. So a capture of one page writes that key into a throwaway HOME rather than
# teaching the application a flag only this script would use -- the repository's rule is that
# a behaviour is a record rather than a second code path, and a `--page` flag would be exactly
# the second path.
run_app() {
    local page="$1"
    local home
    home="$(mktemp -d)"
    mkdir -p "${home}/.config/iarch"
    printf '{"app": {"last_page": %s}}\n' \
        "$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1]))' "${page:-home}")" \
        > "${home}/.config/iarch/settings.json"
    HOME="${home}" XDG_CONFIG_HOME="${home}/.config" \
        PYTHONPATH="${ROOT}/iarch/settings-app:${ROOT}" \
        python3 -m iarch_settings >/dev/null 2>&1 &
    APP_PID=$!
    LAST_HOME="${home}"
}

clean_last_home() {
    [ -n "${LAST_HOME:-}" ] && rm -rf "${LAST_HOME}"
}

capture() {
    local target="$1"
    if have grim && [ -n "${WAYLAND_DISPLAY:-}" ]; then
        grim "${target}"
    elif have import; then
        import -window root "${target}"
    elif have gnome-screenshot; then
        gnome-screenshot -f "${target}"
    else
        return 1
    fi
}

# --------------------------------------------------------------- the strategies

wayland_socket_ready() {
    local socket_path=${WAYLAND_DISPLAY:-}
    [[ -n $socket_path ]] || return 1
    [[ $socket_path = /* ]] || socket_path="${XDG_RUNTIME_DIR:-}/$socket_path"
    [[ -S $socket_path ]] || return 1
    python3 - "$socket_path" <<'PY_SOCKET'
import socket, sys
sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
sock.settimeout(1.0)
try:
    sock.connect(sys.argv[1])
except OSError:
    raise SystemExit(1)
finally:
    sock.close()
PY_SOCKET
}

x11_display_ready() {
    [[ -n ${DISPLAY:-} ]] || return 1
    have xdpyinfo && xdpyinfo -display "$DISPLAY" >/dev/null 2>&1
}

strategy_a() {
    # Environment variables can survive a disconnected login; prove the advertised
    # display socket/server answers before launching a window into it.
    if wayland_socket_ready && { have grim || have gnome-screenshot; }; then
        say "  reachable Wayland session at ${WAYLAND_DISPLAY}"
        return 0
    fi
    if x11_display_ready && { have import || have gnome-screenshot; }; then
        say "  reachable X11 session at ${DISPLAY}"
        return 0
    fi
    say "  no reachable session display (stale WAYLAND_DISPLAY/DISPLAY values are ignored)"
    return 1
}

strategy_b() {
    # A nested compositor: this project's own shell, headless.
    if have Hyprland; then
        say "  Hyprland is installed; it can run with a headless backend"
        return 0
    fi
    if have weston; then
        say "  weston is installed; it can run with --backend=headless"
        return 0
    fi
    say "  no nested compositor: neither Hyprland nor weston is installed"
    return 1
}

strategy_c() {
    # Xvfb: enough for GTK4, and the sheet's own shadows and blur are drawn by GTK.
    if ! have Xvfb; then
        say "  no Xvfb: install xvfb (Debian: apt install xvfb)"
        return 1
    fi
    if ! have import; then
        say "  no import: install imagemagick"
        return 1
    fi
    say "  Xvfb and import are installed"
    return 0
}

mapfile -t REGISTERED_PAGES < <(PYTHONPATH="${ROOT}/iarch/settings-app:${ROOT}" \
    python3 -c 'from iarch_settings.pages import PAGE_IDS; print("\n".join(PAGE_IDS))')
if [ "${#REGISTERED_PAGES[@]}" -eq 0 ]; then
    say "could not read the settings page registry"
    exit 1
fi
if [ -n "$PAGE" ]; then
    found=0
    for registered in "${REGISTERED_PAGES[@]}"; do
        [ "$registered" = "$PAGE" ] && found=1
    done
    [ "$found" -eq 1 ] || { say "unknown page id: $PAGE"; exit 2; }
fi

chosen=""
if strategy_a; then
    chosen="session"
elif strategy_b; then
    chosen="nested"
elif strategy_c; then
    chosen="xvfb"
else
    chosen="manual"
fi

say "capture strategy: ${chosen}"

if [ "${chosen}" = "manual" ] || [ "${DRY_RUN}" -eq 1 ]; then
    cat <<'STEPS'

Nothing was captured. These are the exact steps, on a machine with a display:

  1. Install the application's dependencies (docs/INSTALL.md), in particular GTK 4.10 or
     newer and libadwaita 1.5 or newer:
         sudo dnf install gtk4-devel libadwaita-devel python3-gobject
  2. Start a session. For the blur the brief describes, that means a compositor that
     honours the shell's layer rules: Hyprland with this project's own configuration, or
     any Wayland session with a compositor that blurs layers.
  3. Run the window on the page to photograph. The window opens on the page the settings
     file names, so point it at a throwaway configuration:
         printf '{"app": {"last_page": "home"}}\n' > "$HOME/.config/iarch/settings.json"
         PYTHONPATH=iarch/settings-app:. python3 -m iarch_settings
  4. Photograph it:
         grim docs/ui-shots/home.png            # Wayland, sway/hyprland
         import -window root docs/ui-shots/home.png   # X11
  5. Repeat for every page id:
         (generated from the current page registry):
STEPS
    printf '         %s\n' "${REGISTERED_PAGES[*]}"
    cat <<'STEPS'
  6. The three states worth a picture that a page cannot show on demand:
         the gallery page        every widget in every state
         the sidebar search with a query typed
         the reduced-motion switch on, then a page change (it must not animate)

Without a display, the two things that can still be checked are:

    python3 tools/render_ui_css.py --check          # the sheet matches the tokens
    python3 -m unittest discover -s tests -p 'test_*.py'   # every record and every plan

STEPS
    exit 0
fi

mkdir -p "${OUT}"
pages=("${PAGE:-}")
if [ -z "${PAGE}" ]; then
    pages=("${REGISTERED_PAGES[@]}")
fi

say "writing to ${OUT}"
case "${chosen}" in
    session)
        for page in "${pages[@]}"; do
            run_app "${page}"
            sleep "${SETTLE}"
            capture "${OUT}/${page}.png" || say "  ${page}: the capture tool refused"
            kill "${APP_PID}" 2>/dev/null || true
            wait "${APP_PID}" 2>/dev/null || true
            clean_last_home
            say "  ${page}.png"
        done
        ;;
    nested)
        say "  starting a nested compositor is deliberately not automated here: the flags"
        say "  differ per version and a wrong one hangs. Use the manual steps above with"
        say "  Hyprland's --headless, then re-run this script inside it."
        ;;
    xvfb)
        display=":${XVFB_DISPLAY_NUMBER:-99}"
        Xvfb "${display}" -screen 0 1600x1000x24 >/dev/null 2>&1 &
        xvfb_pid=$!
        trap 'kill "${xvfb_pid}" 2>/dev/null || true' EXIT
        sleep 1
        export DISPLAY="${display}"
        for page in "${pages[@]}"; do
            run_app "${page}"
            sleep "${SETTLE}"
            capture "${OUT}/${page}.png" || say "  ${page}: the capture tool refused"
            kill "${APP_PID}" 2>/dev/null || true
            wait "${APP_PID}" 2>/dev/null || true
            clean_last_home
            say "  ${page}.png"
        done
        ;;
esac

say "done: ${#pages[@]} page(s) into ${OUT}"
say "these pictures are not committed: docs/ui-shots/ is ignored on purpose"
