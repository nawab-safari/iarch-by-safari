#!/bin/bash

export LC_MESSAGES=C
export LANG=C

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"

# Product identity: single source of truth (see docs/BRANDING.md, Rule 1).
# Sourcing keeps installers and branding/product.env from drifting apart; the
# fallback only fires when a checkout is missing its branding file.
if [ -f "$SCRIPT_DIR/branding/product.env" ]; then
    # shellcheck source=branding/product.env
    . "$SCRIPT_DIR/branding/product.env"
fi
IARCH_PRODUCT_NAME=${IARCH_PRODUCT_NAME:-iArch by Safari}
IARCH_PRODUCT_TAGLINE=${IARCH_PRODUCT_TAGLINE:-Glass Hyprland desktop session for Arch Linux and Fedora}

# --- Arguments ---
#
# Three switches, because an installer with a flag for every step is a second
# installer nobody tests. --yes takes the default every prompt advertises -- it
# does not answer "yes" to everything, and the difference matters at the prompt
# that removes packages, whose advertised default is no. --preflight-only prints
# the read-only report and stops, which needs no root and changes nothing, so
# "would this even run here" is a question a person can ask before deciding.
# An argument this script does not know is a refusal: a typo answered with a
# question is a typo answered at the worst possible moment.
ASSUME_YES=0
PREFLIGHT_ONLY=0
SESSION_MODE=classic
SESSION_EXPLICIT=0
THEME_SELECTION=all
THEMES_EXPLICIT=0
DEFAULT_ENGINE=classic
ENGINE_EXPLICIT=0
INSTALL_PRESET=''
DRY_RUN=0
RESUME_MODE=0
REPAIR_MODE=0
UPDATE_MODE=0
UNINSTALL_MODE=0
DOCTOR_MODE=0
DISTRO_OVERRIDE=''
ORIGINAL_ARGS=("$@")
#: --plain asks for the text questionnaire even on a terminal. It exists because the
#: wizard is new and the old path still works: a person who wants the fourteen prompts
#: can have them, and a bug in the wizard is not a machine nobody can install.
PLAIN_UI=0
#: --answers FILE hands the wizard every decision at once. It is refused together with
#: --yes, because both answer the same questions and one of them would silently win.
ANSWERS_FILE=''
#: --allow-derivative says "I know this is EndeavourOS/Manjaro/CachyOS" without a
#: prompt. The report still prints the warning; it just does not ask.
ALLOW_DERIVATIVE=0
#: Whether the plan file the front end wrote has been read yet.
PLAN_LOADED=0
#: --yay asks for the repository path to run through yay. Off by default, and the
#: default is not timidity: yay is not in a fresh Arch install, so a run that used it
#: unconditionally would fail at its first package step on the machine this installer
#: exists for. A run that passes the flag gets yay for the repositories and the AUR,
#: which is what a BlackArch or AUR-heavy machine expects.
USE_YAY=0

usage() {
    cat <<USAGE
Usage: ./install.sh [--session classic|dynamic|legacy|all] [--themes all|none|LIST]
                  [--engine classic|dynamic] [--preset recommended|minimal|custom]
                  [--dry-run] [--resume] [--repair] [--update] [--uninstall] [--doctor]
                  [--yes] [--plain] [--answers FILE] [--allow-derivative] [--yay]
                  [--preflight-only] [--help]

  --session MODE    Select classic, dynamic, legacy v4, or all session payloads.
  --themes SELECT   Select all, none, or a comma-separated pack/preset ID list.
  --engine ENGINE   Record the intended login engine: classic or dynamic.
  --preset NAME     Choose recommended, minimal, or custom package scope.
  --dry-run         Run read-only checks and print the proposed scope; change nothing.
  --resume          Re-run the last saved plan; completed safe steps are idempotent.
  --repair          Re-run the install transaction to repair missing managed files.
  --update          Re-run the managed install using the current repository checkout.
  --uninstall       Run the existing conservative config/manifest rollback path.
  --doctor          Read-only system report; does not ask for sudo or make changes.
  --yes             Take the default each prompt advertises and ask nothing.
                    Prompts whose default is "no" still mean no: this is not
                    "answer yes to everything".
  --plain           Ask the text questionnaire instead of opening the wizard.
                    The wizard needs a terminal; this is for a person who would
                    rather type than press Enter.
  --answers FILE    Read every answer from FILE (or - for stdin) and open no
                    screen. The format is key=value, one per line; ./install_ui.py
                    --help lists the keys. A bad file exits 2 and changes nothing.
  --allow-derivative
                    Do not stop for confirmation on an Arch-based derivative such
                    as EndeavourOS, Manjaro or CachyOS. The warning is still
                    printed. A machine with no pacman is still refused.
  --yay             Install the repositories through yay instead of pacman, in the
                    same transaction, as your user. yay is installed first when it is
                    missing. Use this on BlackArch, or on any machine whose packages
                    mostly come from the AUR. Without it pacman installs the
                    repositories and yay is used only for AUR names, which is what
                    Arch's own guidelines ask for.
  --preflight-only  Print the read-only hardware and environment report from
                    tools/preflight.py and exit. Needs no root, changes nothing.
  --help            This text.

Without --yes or --answers the installer needs a terminal: it opens the wizard
there, or asks the questions with --plain. It refuses to start without one
rather than reading answers out of a pipe. --preflight-only needs nothing.

The wizard's answers are written to ~/.local/state/iarch/install-plan.json and
read back by this script; nothing in the plan is executed.
USAGE
}

while [ $# -gt 0 ]; do
    case "$1" in
        --session|--themes|--engine|--preset|--distro)
            option=$1
            if [ $# -lt 2 ]; then echo "ERROR: $option needs a value." >&2; exit 2; fi
            value=$2
            case "$option" in
                --session) SESSION_MODE=$value; SESSION_EXPLICIT=1 ;;
                --themes) THEME_SELECTION=$value; THEMES_EXPLICIT=1 ;;
                --engine) DEFAULT_ENGINE=$value; ENGINE_EXPLICIT=1 ;;
                --preset) INSTALL_PRESET=$value ;;
                --distro) DISTRO_OVERRIDE=$value ;;
            esac
            shift 2
            ;;
        --dry-run) DRY_RUN=1; shift ;;
        --resume) RESUME_MODE=1; shift ;;
        --repair) REPAIR_MODE=1; shift ;;
        --update) UPDATE_MODE=1; shift ;;
        --uninstall) UNINSTALL_MODE=1; shift ;;
        --doctor) DOCTOR_MODE=1; shift ;;
        --yes|-y)
            ASSUME_YES=1
            shift
            ;;
        --yay)
            USE_YAY=1
            shift
            ;;
        --plain)
            PLAIN_UI=1
            shift
            ;;
        --answers)
            if [ $# -lt 2 ]; then
                echo "ERROR: --answers needs a file (or - for stdin)." >&2
                exit 2
            fi
            ANSWERS_FILE=$2
            shift 2
            ;;
        --allow-derivative)
            ALLOW_DERIVATIVE=1
            shift
            ;;
        --preflight-only)
            PREFLIGHT_ONLY=1
            shift
            ;;
        --help|-h)
            usage
            exit 0
            ;;
        *)
            echo "ERROR: unknown argument '$1'." >&2
            usage >&2
            exit 2
            ;;
    esac
done

case "$SESSION_MODE" in classic|dynamic|legacy|all) ;; *) echo "ERROR: --session must be classic, dynamic, legacy, or all." >&2; exit 2 ;; esac
case "$THEME_SELECTION" in all|none) ;; *) [[ "$THEME_SELECTION" =~ ^[A-Za-z0-9._,-]+$ ]] || { echo "ERROR: invalid --themes list." >&2; exit 2; } ;; esac
case "$DEFAULT_ENGINE" in classic|dynamic) ;; *) echo "ERROR: --engine must be classic or dynamic." >&2; exit 2 ;; esac
if [ -n "$INSTALL_PRESET" ]; then
    case "$INSTALL_PRESET" in recommended|minimal|custom) ;; *) echo "ERROR: --preset must be recommended, minimal, or custom." >&2; exit 2 ;; esac
fi
if [ "$ENGINE_EXPLICIT" -eq 1 ] && [ "$DEFAULT_ENGINE" = dynamic ] && [ "$SESSION_EXPLICIT" -eq 0 ]; then
    SESSION_MODE=dynamic
fi
MODE_COUNT=$((DRY_RUN + RESUME_MODE + REPAIR_MODE + UPDATE_MODE + UNINSTALL_MODE + DOCTOR_MODE + PREFLIGHT_ONLY))
if [ "$MODE_COUNT" -gt 1 ]; then echo "ERROR: choose only one of dry-run/resume/repair/update/uninstall/doctor/preflight-only." >&2; exit 2; fi

# Read-only modes intentionally exit before elevation, plan writes, or mutation.
installer_target() {
    if [ -n "$DISTRO_OVERRIDE" ]; then printf '%s\n' "$DISTRO_OVERRIDE"; return; fi
    if [ -r /etc/os-release ] && grep -qi '^ID=fedora$' /etc/os-release; then printf 'fedora\n'; else printf 'arch\n'; fi
}
if [ "$DOCTOR_MODE" -eq 1 ]; then
    command -v python3 >/dev/null 2>&1 || { echo "Python 3 is needed for the read-only report." >&2; exit 30; }
    target=$(installer_target)
    python3 "$SCRIPT_DIR/tools/preflight.py" --json --target "$target"
    exit 0
fi
if [ "$DRY_RUN" -eq 1 ]; then
    command -v python3 >/dev/null 2>&1 || { echo "Python 3 is needed for the read-only report." >&2; exit 30; }
    target=$(installer_target)
    echo "Read-only plan: session=$SESSION_MODE themes=$THEME_SELECTION engine=$DEFAULT_ENGINE preset=${INSTALL_PRESET:-recommended}"
    echo "No package, config, service, or login-manager changes will be made."
    if python3 "$SCRIPT_DIR/tools/preflight.py" --status --target "$target"; then
        exit 0
    else
        exit 30
    fi
fi
if [ "$UNINSTALL_MODE" -eq 1 ]; then
    export IARCH_ASSUME_YES=$ASSUME_YES
    exec bash "$SCRIPT_DIR/lib/installer-modes/uninstall.sh"
fi
if [ "$(installer_target)" = fedora ]; then
    fedora_args=()
    [ "$ASSUME_YES" -eq 1 ] && fedora_args+=(--yes)
    [ "$PREFLIGHT_ONLY" -eq 1 ] && fedora_args+=(--preflight-only)
    exec bash "$SCRIPT_DIR/lib/installer-modes/fedora.sh" "${fedora_args[@]}"
fi

if [ -n "$ANSWERS_FILE" ] && [ "$ASSUME_YES" -eq 1 ]; then
    echo "ERROR: --answers and --yes answer the same questions; pass one of them." >&2
    exit 2
fi

# The report is the one thing this script can do before it asks for anything:
# it needs no root, changes nothing, and answers "would this even run here". So
# it runs here, before the elevation and before the first prompt -- a question
# about whether an install would work is not a question that should need the
# privilege the install is asking for. $REPO_DIR is not assigned yet at this
# point, which is why this reads $SCRIPT_DIR.
if [ "$PREFLIGHT_ONLY" -eq 1 ]; then
    if ! command -v python3 >/dev/null 2>&1; then
        echo "ERROR: python3 is not installed and the report needs it." >&2
        exit 127
    fi
    if [ ! -f "$SCRIPT_DIR/tools/preflight.py" ]; then
        echo "ERROR: tools/preflight.py is missing; this checkout is incomplete." >&2
        exit 2
    fi
    python3 "$SCRIPT_DIR/tools/preflight.py" --target "$(installer_target)"
    exit $?
fi

# --- Elevation ---------------------------------------------------------------
#
# Not a root shell: this script re-runs itself with sudo, after saying so once. The old
# message was "This script must be run as root", which asks a person to know how this
# script wants to be started; the installer knows, so it does it. Re-exec happens before
# the preflight report so that a normal user gets the report and the wizard, and only the
# steps that change the machine run elevated -- which is the split the report's read-only
# promise already claimed.
#
# $SUDO_USER is preserved by sudo itself, and `ACTUAL_USER` below is derived from it, so
# a re-exec lands in the same place a hand-typed `sudo ./install.sh` did.


# A checkout that is missing the report is refused here, before the elevation, because
# the re-exec would otherwise hand the message to root: sudo's own "command not found"
# is not an explanation a person can act on.
if [ ! -f "$SCRIPT_DIR/tools/preflight.py" ]; then
    echo "ERROR: tools/preflight.py is missing; this checkout is incomplete." >&2
    exit 2
fi
if [ ! -f "$SCRIPT_DIR/install_ui.py" ]; then
    echo "ERROR: install_ui.py is missing; this checkout is incomplete." >&2
    exit 2
fi

if [ "$(id -u)" -ne 0 ]; then
    if [ "$PREFLIGHT_ONLY" -eq 1 ]; then
        : # read-only, and the report is written where the user can read it
    elif ! command -v sudo >/dev/null 2>&1; then
        echo "ERROR: this install changes system files and needs root; sudo is not installed." >&2
        echo "       Install sudo and run ./install.sh again, or run it as root from a" >&2
        echo "       terminal that has one. The report alone needs neither: --preflight-only." >&2
        exit 1
    else
        echo "This install changes system packages, services and the login manager, so it"
        echo "continues as root. Re-running: sudo $0 $*"
        exec sudo -- bash "$0" "${ORIGINAL_ARGS[@]}"
    fi
fi

print_product_banner() {
    echo ""
    echo "  ${IARCH_PRODUCT_NAME}"
    echo "  ${IARCH_PRODUCT_TAGLINE}"
    echo "  ------------------------------------------------------------"
}

append_unique_package() {
    local -n package_list="$1"
    local package="$2"
    local existing_package

    for existing_package in "${package_list[@]}"; do
        if [ "$existing_package" = "$package" ]; then
            return 0
        fi
    done

    package_list+=("$package")
}

# read_answer PROMPT DEFAULT prints the line a person typed, or DEFAULT when
# there is nothing left to read; every prompt here assigns it with
# `VAR=$(read_answer ...)`. It exists because `read` fails at end of input and
# leaves the variable empty, and an empty answer is not one of the branches a
# `(y/n)` question offers: every prompt in this script used to print "Please
# answer 'y' or 'n'." and ask again, forever, with nothing to read. Ctrl-D at
# any prompt hung the installer, and a run with stdin closed spun before it
# reached a single package step. DEFAULT is the answer the prompt's own text
# advertises -- the N of a `(y/N)` question, the empty line a list prompt already
# treats as "none" -- so taking it changes nothing about what a person who
# presses Enter gets.
#
# The answer is printed rather than assigned by name so that each of the
# fourteen call sites still shows which variable it sets: an assignment hidden
# inside a helper is invisible at the place that asks the question, and to
# anything that reads the script without running it.
#
# --yes is honoured here rather than at fourteen call sites, so that one flag
# means the same thing everywhere: every prompt takes the default it advertises
# and the run says which one it took.
read_answer() {
    # The behaviour lives in lib/iarch-common.sh, which also answers
    # `fedora_install.sh`. What stays here is this installer's environment
    # switch: ASSUME_YES is set by the argument parser above, and the helper
    # reads IARCH_ASSUME_YES, so the two are bridged in one place rather than
    # at fourteen call sites.
    if [ "${ASSUME_YES-0}" -eq 1 ]; then
        # Read by lib/iarch-common.sh, which is sourced above this line.
        # shellcheck disable=SC2034
        IARCH_ASSUME_YES=1
    fi
    # This installer has said "(--yes)" since the flag was added, so the helper
    # is told what to call the switch rather than saying "assumed".
    iarch::ask_default "$1" "$2" --yes
}

if [ ! -f /etc/pacman.conf ]; then
    echo "File [/etc/pacman.conf] not found!"
    exit 1
fi

# --- Configuration ---
# echilon, tonekneeo, xnyte
# Get the actual user running the script (not root)
if [ -n "$SUDO_USER" ] && [ "$SUDO_USER" != "root" ]; then
    ACTUAL_USER="$SUDO_USER"
else
    ACTUAL_USER=$(logname 2>/dev/null)
fi

if [ -z "$ACTUAL_USER" ] || [ "$ACTUAL_USER" = "root" ]; then
    echo "ERROR: Could not determine a non-root target user. Run this script with sudo from your normal user account."
    exit 1
fi

ACTUAL_USER_HOME=$(getent passwd "$ACTUAL_USER" | cut -d: -f6)
if [ -z "$ACTUAL_USER_HOME" ] || [ ! -d "$ACTUAL_USER_HOME" ]; then
    echo "ERROR: Could not determine home directory for user '$ACTUAL_USER'."
    exit 1
fi

REPO_DIR="$SCRIPT_DIR"
CONFIG_DIR="$ACTUAL_USER_HOME/.config"
DDCUTIL_ENABLED=0

# Every package transaction below goes through this library. It reads the state
# of each target out of the local database, prints the plan, and hands pacman
# --needed, so a machine that is already up to date installs nothing and says so
# instead of opening a transaction for eighty-seven names it already has.
if [ ! -f "$REPO_DIR/lib/packages.sh" ]; then
    echo "ERROR: lib/packages.sh is missing; this checkout is incomplete." >&2
    exit 1
fi
# shellcheck source=lib/packages.sh
. "$REPO_DIR/lib/packages.sh"

# The safety and output helpers every script in this repository shares. It is
# sourced rather than copied so `install.sh`, `fedora_install.sh` and the
# runtime scripts cannot drift apart about what a backup, a manifest line or a
# prompt does (INS-09). `read_answer` and the three message helpers below are
# this file's own names for `iarch::` helpers, because forty-three call sites
# already say `msg`, `info` and `error`, and renaming them would have been a
# large diff that changed no behaviour.
if [ ! -f "$REPO_DIR/lib/iarch-common.sh" ]; then
    echo "ERROR: lib/iarch-common.sh is missing; this checkout is incomplete." >&2
    exit 1
fi
# shellcheck source=lib/iarch-common.sh
if ! . "$REPO_DIR/lib/iarch-common.sh"; then
    echo "ERROR: lib/iarch-common.sh could not be loaded." >&2
    exit 1
fi

#: Where the read-only report goes. It is written once per run, it is the same
#: file the first step's decision comes from, and it is recorded in the install
#: manifest, so "what did this machine look like before the installer touched it"
#: has an answer after the run and not only during it.
preflight_report_path() {
    printf '%s\n' "$ACTUAL_USER_HOME/.local/state/iarch/preflight.json"
}

PREFLIGHT_JSON=''

#: The family tools/preflight.py read, cached because prepare_yay and the report step
#: both need it and neither should run the probe twice.
IARCH_DISTRO_FAMILY=''

# preflight_family prints `blackarch`, `arch`, `fedora` or `other` from the report this
# run already wrote. It is a read of that file, not a second probe.
preflight_family() {
    local tool="$REPO_DIR/tools/preflight.py" path
    if [ -n "$IARCH_DISTRO_FAMILY" ]; then
        printf '%s\n' "$IARCH_DISTRO_FAMILY"
        return 0
    fi
    if [ ! -f "$tool" ] || ! command -v python3 >/dev/null 2>&1; then
        return 1
    fi
    if ! path="$(preflight_collect 2>/dev/null)"; then
        return 1
    fi
    IARCH_DISTRO_FAMILY="$(python3 -c '
import json, sys
sys.path.insert(0, sys.argv[1])
from tools import preflight
report = json.load(open(sys.argv[2], encoding="utf-8"))
print("blackarch" if preflight.is_blackarch(report) else preflight.family(report))
' "$REPO_DIR" "$path" 2>/dev/null)" || return 1
    printf '%s\n' "$IARCH_DISTRO_FAMILY"
}

# prepare_yay decides how the repositories are installed on this machine, and does it
# before any package step so nothing downstream has to guess.
#
# Three cases, in this order:
#   * the run asked for --yay, or the machine is BlackArch, which is an Arch install
#     whose packages come from the AUR as a matter of course. yay is installed first
#     (from the AUR, the way its own instructions say), then the repository path is
#     handed to it.
#   * otherwise pacman installs the repositories and yay is used only for the AUR
#     names, which is what Arch's packaging guidelines ask for and what this script did
#     before this step existed.
# A missing yay is never fatal. The run says so and stays on pacman, because an
# installer that refuses to install anything because of a preference is worse than one
# that installs with the tool that is already there.
prepare_yay() {
    local family='' want=0 build_dir=''
    if [ "$USE_YAY" -eq 1 ]; then want=1; fi
    if family="$(preflight_family)"; then
        if [ "$family" = 'blackarch' ]; then
            want=1
            step_note "BlackArch: the Arch path applies, and the repositories go through yay"
        fi
    fi
    if ! command -v yay >/dev/null 2>&1; then
        if [ "$want" -eq 0 ]; then
            step_skip "yay is not installed; pacman installs the repositories and yay takes the AUR names"
            return 0
        fi
        # Only this branch needs privilege -- handing an existing yay the repository
        # path does not -- and the installer is normally root anyway. Saying so here
        # beats a wall of pacman and makepkg permission errors later.
        if [ "$(id -u)" -ne 0 ] && ! { command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; }; then
            step_fail "installing yay needs root, to install packages and to build, and this run is not root"
            return 1
        fi
        step_note "yay is not installed; installing it from the AUR"
        # yay builds under makepkg, which needs base-devel, and its PKGBUILD imports
        # setuptools, which is not in base-devel. The decision to install them is the
        # same classify-report-transaction every other package step makes, so it goes
        # through lib/packages.sh and re-runs as a no-op on a machine that has them.
        if ! packages_install "yay build dependencies" base-devel git python-setuptools python-wheel >&2; then
            step_fail "the packages yay builds with could not be installed; the run will use pacman"
            return 1
        fi
        build_dir="$(mktemp -d)" || {
            step_fail "there was nowhere to build yay; the run will use pacman"
            return 1
        }
        if ! sudo -u "$ACTUAL_USER" git clone --depth 1 https://aur.archlinux.org/yay.git "$build_dir/yay" >&2; then
            rm -rf -- "$build_dir"
            step_fail "yay could not be cloned from the AUR; the run will use pacman"
            return 1
        fi
        if ! (cd "$build_dir/yay" && sudo -u "$ACTUAL_USER" env HOME="$ACTUAL_USER_HOME" makepkg -si) >&2; then
            rm -rf -- "$build_dir"
            step_fail "yay could not be built; the run will use pacman"
            return 1
        fi
        rm -rf -- "$build_dir"
        if ! command -v yay >/dev/null 2>&1; then
            step_fail "yay was built but is not on PATH; the run will use pacman"
            return 1
        fi
    fi
    if [ "$want" -eq 0 ]; then
        step_note "yay is already installed; the repositories stay on pacman and yay takes the AUR names"
        return 0
    fi
    if ! packages_use_yay "$ACTUAL_USER"; then
        step_fail "yay could not be used; the run will install with pacman"
        return 1
    fi
    # yay resolves a name that exists in both sources to the repository package, which
    # is the same answer pacman gives, so the plan every later step prints is unchanged.
    step_note "repositories and AUR names both go through yay, as $ACTUAL_USER"
}


# preflight_collect writes the report if this run has not written it yet and
# prints its path. It is read-only by construction: tools/preflight.py reads
# /proc, /sys, four reporting commands and nothing else, which is what makes it
# safe to run before the first privileged step -- and what lets it run before the
# prompts, where --yes needs its answer about an NVIDIA controller.
preflight_collect() {
    local tool="$REPO_DIR/tools/preflight.py" path dir
    if [ -n "$PREFLIGHT_JSON" ]; then
        printf '%s\n' "$PREFLIGHT_JSON"
        return 0
    fi
    if ! command -v python3 >/dev/null 2>&1; then
        return 127
    fi
    if [ ! -f "$tool" ]; then
        return 2
    fi
    path="$(preflight_report_path)"
    dir="$(dirname -- "$path")"
    if command -v sudo >/dev/null 2>&1; then
        sudo -u "$ACTUAL_USER" mkdir -p -- "$dir" 2>/dev/null || mkdir -p -- "$dir"
    else
        mkdir -p -- "$dir"
    fi
    if ! python3 "$tool" --json > "$path" 2>/dev/null; then
        return 1
    fi
    chown "$ACTUAL_USER:$ACTUAL_USER" -- "$path" 2>/dev/null || true
    PREFLIGHT_JSON="$path"
    printf '%s\n' "$path"
}

# --- The plan, the wizard, and the checks a machine must pass -----------------
#
# Three things live here, in the order a run meets them: the report's six-row status
# table, the findings that can stop the run, and the plan file the wizard writes. The
# plan is the only way a choice reaches the package steps, so `install_ui.py` and the
# questionnaire below are answers to the same question rather than two installers.

# report_field NAME prints one field of the report, lower-cased so a JSON boolean reads
# as the y/n a prompt wants. Empty, and a failure, when there is no report: a missing
# python3 must not become a claim about the machine.
report_field() {
    local path
    path="$(preflight_collect)" || return 1
    python3 - "$path" "$1" <<'PY' 2>/dev/null
import json, sys
value = json.load(open(sys.argv[1], encoding="utf-8")).get(sys.argv[2], "")
print(str(value).lower() if isinstance(value, bool) else value)
PY
}

# preflight_status_table prints the six rows, and is a thin shell around the one Python
# function that also serves `tools/preflight.py --status`: a terminal and a log must not
# disagree about the same machine, so the widths are computed once.
preflight_status_table() {
    local path
    if ! path="$(preflight_collect)"; then
        step_note "the report could not be collected, so there is no table to print"
        return 0
    fi
    # The rows go to stdout, where `--status` also prints them, and the findings go
    # through step_note to stderr: the two streams keep their order per stream, so a
    # terminal shows table first because that is the order they are written in.
    python3 - "$REPO_DIR" "$path" <<'PY' 2>/dev/null || true
import json, sys
sys.path.insert(0, sys.argv[1])
from tools import preflight
report = json.load(open(sys.argv[2], encoding="utf-8"))
print("")
print("  Checks before anything changes (read-only):")
for label, state, detail in preflight.status_table(report):
    print(f"    {label:<16} {state.lower():<8} {detail}")
print("")
PY
}

# preflight_gate is the part of the report that can stop this run, and it runs before the
# first question. A blocker is a machine this installer cannot install on: no pacman, a
# locked database, Fedora on the Arch installer. An Arch-based derivative is not one -- it
# is a warning with a question, because BlackArch, EndeavourOS, Manjaro and CachyOS all
# install from the same repositories this script asks for, with service names and a
# greeter that are the same until they are not.
preflight_gate() {
    local blockers derivative lock_wait=0
    if [ "$(report_field pacman_lock 2>/dev/null || printf false)" = true ]; then
        if command -v pgrep >/dev/null 2>&1 && { pgrep -x pacman >/dev/null 2>&1 || pgrep -x yay >/dev/null 2>&1; }; then
            echo "Another package operation is active. Waiting up to 20 minutes; its lock will not be removed."
            while { pgrep -x pacman >/dev/null 2>&1 || pgrep -x yay >/dev/null 2>&1; } && [ "$lock_wait" -lt 1200 ]; do
                sleep 2
                lock_wait=$((lock_wait + 2))
            done
            if { pgrep -x pacman >/dev/null 2>&1 || pgrep -x yay >/dev/null 2>&1; }; then
                echo "Package operation is still active. Wait for it to finish, then rerun ./install.sh --resume." >&2
                return 1
            fi
            PREFLIGHT_JSON=''
            preflight_collect >/dev/null || return 1
        else
            echo "The pacman database lock exists but no pacman/yay process is visible. Do not delete it automatically." >&2
            echo "Check safely: ps -ef | grep -E '[p]acman|[y]ay'; sudo fuser /var/lib/pacman/db.lck" >&2
            echo "Only after confirming no package transaction is active should an administrator investigate the lock file." >&2
            return 1
        fi
    fi
    blockers=$(preflight_blockers) || return 0
    if [ -n "$blockers" ]; then
        echo ""
        echo "This machine cannot take this install, and nothing has been changed:"
        echo "$blockers" | sed 's/^/  - /'
        echo ""
        echo "The full report is at: $(preflight_collect)"
        echo "The report alone needs neither root nor a decision: ./install.sh --preflight-only"
        return 1
    fi
    derivative=$(preflight_derivatives) || return 0
    if [ -n "$derivative" ]; then
        echo ""
        echo "Warning: $(echo "$derivative" | head -n1)"
        if ! confirm_derivative; then
            return 1
        fi
        if plan_answers && [ "${PLAN_ALLOW_DERIVATIVE:-0}" -ne 1 ] && [ "$ALLOW_DERIVATIVE" -eq 0 ]; then
            step_note "the plan itself did not accept the derivative; --allow-derivative accepts it"
            return 1
        fi
    fi
    confirm_live_media || return 1
    return 0
}

# preflight_blockers prints one line per finding that stops a run, or nothing.
preflight_blockers() {
    local path
    if ! path="$(preflight_collect)"; then
        return 1
    fi
    python3 - "$REPO_DIR" "$path" <<'PY' 2>/dev/null
import json, sys
sys.path.insert(0, sys.argv[1])
from tools import preflight
report = json.load(open(sys.argv[2], encoding="utf-8"))
# The derivative decision is the gate's, not this helper's: `findings()` keeps the raw
# kinds, so a DERIVATIVE finding is not printed here as a blocker whichever flag is set.
found = preflight.findings(report)
for kind, text in found:
    if kind == preflight.BLOCKER:
        print(text)
PY
}

# preflight_derivatives prints the derivative warning, or nothing.
preflight_derivatives() {
    local path
    if ! path="$(preflight_collect)"; then
        return 1
    fi
    python3 - "$REPO_DIR" "$path" <<'PY' 2>/dev/null
import json, sys
sys.path.insert(0, sys.argv[1])
from tools import preflight
report = json.load(open(sys.argv[2], encoding="utf-8"))
# With the allowance a derivative is a warning; the gate below asks about it with its own
# question, so it must not also arrive here as a blocker.
for kind, text in preflight.findings(report):
    if kind == preflight.DERIVATIVE:
        print(text)
PY
}

# confirm_derivative is the one question a derivative gets. --allow-derivative is the
# same yes written down before the run; a run that cannot ask (--yes, or no terminal) does
# not get to assume it, which is why it says so and stops rather than continuing.
confirm_derivative() {
    local answer
    if [ "$ALLOW_DERIVATIVE" -eq 1 ] || [ "${PLAN_ALLOW_DERIVATIVE:-0}" -eq 1 ]; then
        step_note "this is an Arch-based derivative, and --allow-derivative or the plan accepted it"
        return 0
    fi
    if [ "$ASSUME_YES" -eq 1 ] || [ ! -t 0 ]; then
        step_note "this is an Arch-based derivative and this run cannot ask; pass --allow-derivative to accept it"
        return 1
    fi
    echo ""
    echo "  Packages come from the Arch repositories and the AUR, so the names this"
    echo "  installer asks for are the same ones. Service names, the greeter and the"
    echo "  mirrorlist are unverified here."
    echo ""
    answer=$(read_answer "Continue on this Arch-based derivative? (y/N): " n)
    case "$answer" in
        y|Y|yes|YES)
            step_note "derivative accepted at the prompt"
            return 0
            ;;
        *)
            step_note "derivative not accepted; nothing was changed"
            return 1
            ;;
    esac
}

# confirm_live_media is the live session's three answers, and the middle one is why it
# exists: a person on an ISO may only want to read the report. The default is stop.
confirm_live_media() {
    local answer
    if [ "$(report_field live_media)" != "true" ]; then
        return 0
    fi
    echo ""
    echo "  ${BOLD}This is a live session.${ALL_OFF}"
    echo "  Everything installed now is lost at reboot: the root filesystem is in RAM."
    echo "  Packages are unpacked into memory, so a large install can fail on space."
    echo "  A Wayland session may not start while an X11 desktop holds the GPU."
    echo ""
    echo "  1) continue anyway    2) preflight only    3) cancel"
    answer=$(read_answer "  Choose [1-3, default 3]: " 3)
    case "$answer" in
        1)
            step_note "live session accepted; changes are lost at reboot"
            return 0
            ;;
        2)
            echo ""
            echo "The report is at: $(preflight_collect)"
            echo "Nothing was changed."
            exit 0
            ;;
        *)
            echo "Cancelled. Nothing was changed."
            exit 0
            ;;
    esac
}

# plan_path prints where the plan belongs: in the session user's state directory, beside
# the installed-files manifest, so an uninstall and a bug report both find it.
plan_path() {
    printf '%s\n' "$ACTUAL_USER_HOME/.local/state/iarch/install-plan.json"
}

# plan_answers says whether this run already has its answers.
plan_answers() {
    [ "${PLAN_LOADED:-0}" -eq 1 ]
}

# plan_validate refuses a plan that names something this installer cannot install. A plan
# is a file a person may edit, so it is read as data and checked against the same names
# the questionnaire offers -- not trusted because it has the right version number.
plan_validate() {
    local path=$1 name
    case " $PLAN_PRESETS " in
        *" $PLAN_PRESET "*) ;;
        *) echo "ERROR: the plan at $path names preset '$PLAN_PRESET', which this installer does not have." >&2; exit 2 ;;
    esac
    case " $PLAN_BROWSERS " in
        *" $PLAN_BROWSER "*) ;;
        *) echo "ERROR: the plan at $path names browser '$PLAN_BROWSER', which this installer does not install." >&2; exit 2 ;;
    esac
    case " $PLAN_SESSIONS " in *" $PLAN_SESSION "*) ;; *) echo "ERROR: invalid session in $path." >&2; exit 2 ;; esac
    case " $PLAN_ENGINES " in *" $PLAN_ENGINE "*) ;; *) echo "ERROR: invalid login engine in $path." >&2; exit 2 ;; esac
    case " $PLAN_AUDIO_MODES " in
        *" $PLAN_AUDIO_MODE "*) ;;
        *) echo "ERROR: the plan at $path names audio mode '$PLAN_AUDIO_MODE', which this installer does not have." >&2; exit 2 ;;
    esac
    for name in "${PLAN_GAMING_SELECTED[@]}"; do
        case " $PLAN_GAMING " in
            *" $name "*) ;;
            *) echo "ERROR: the plan at $path asks for '$name', which this installer does not install." >&2; exit 2 ;;
        esac
    done
    for name in "${PLAN_PLAYERS_SELECTED[@]}"; do
        case " $PLAN_PLAYERS " in
            *" $name "*) ;;
            *) echo "ERROR: the plan at $path asks for '$name', which this installer does not install." >&2; exit 2 ;;
        esac
    done
    for name in "${PLAN_THEMES_SELECTED[@]:-}"; do
        case " $PLAN_THEMES " in
            *" $name "*) ;;
            *) echo "ERROR: the plan at $path asks for unknown theme '$name'." >&2; exit 2 ;;
        esac
    done
}

# plan_read PATH loads a plan into the PLAN_* variables.
#
# The JSON is turned into assignments by python3 and then evaluated, rather than parsed
# with grep, because every value is quoted with shlex: nothing in the file can execute. The
# variables are read by the same branches the questionnaire writes, so a plan that says
# "custom, wine and mpv, no printer" installs exactly what a person who answered that way
# would get -- and if the two ever disagree, plan_answers() means the questions never run.
plan_read() {
    local path=$1 body
    [ -f "$path" ] || return 1
    if ! body=$(python3 - "$path" <<'PY'
import json, shlex, sys
try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        plan = json.load(handle)
except (OSError, ValueError) as exc:
    print(f"plan: could not read {sys.argv[1]}: {exc}", file=sys.stderr)
    raise SystemExit(2)
if not isinstance(plan, dict) or plan.get("version") != 1:
    print(f"plan: {sys.argv[1]} is not a plan this installer wrote", file=sys.stderr)
    raise SystemExit(2)
def name(key, as_key=None):
    variable = (as_key or key).upper()
    print(f"PLAN_{variable}={shlex.quote(str(plan.get(key, '')))}")
name("preset")
name("browser")
print(f"PLAN_SESSION={shlex.quote(str(plan.get('session', 'classic')))}")
print(f"PLAN_ENGINE={shlex.quote(str(plan.get('engine', 'classic')))}")
# The plan calls it `audio`; the installer's variable is PLAN_AUDIO_MODE, because
# AUDIO_MODE is the variable the questionnaire sets.
name("audio", as_key="audio_mode")
for key in ("gaming", "players", "themes"):
    values = plan.get(key) or []
    if key == "themes" and not values:
        values = ["ember", "gold-noir", "violet-dusk", "forest-mist", "mauve-eclipse", "crimson-flow",
                  "midnight-glass", "frosted-light", "aurora", "crimson-plasma", "tokyo-night-glass", "mono-ice"]
    if isinstance(values, str):
        values = values.split()
    print(f"PLAN_{key.upper()}_SELECTED=({' '.join(shlex.quote(str(v)) for v in values)})")
for key in ("optional_all", "printer", "bluetooth", "vlc_plugins", "nvidia",
            "allow_derivative"):
    print(f"PLAN_{key.upper()}={1 if plan.get(key) else 0}")
name("theme")
print(f"PLAN_PROVENANCE={shlex.quote(str(plan.get('made_by', 'plan')))}")
PY
    ); then
        echo "ERROR: the plan at $path could not be read; nothing was changed." >&2
        exit 2
    fi
    eval "$body"
    plan_validate "$path"
    if [ "${SESSION_EXPLICIT:-0}" -eq 0 ]; then SESSION_MODE=$PLAN_SESSION; fi
    if [ "${ENGINE_EXPLICIT:-0}" -eq 0 ]; then DEFAULT_ENGINE=$PLAN_ENGINE; fi
    if [ "${THEMES_EXPLICIT:-0}" -eq 0 ]; then THEME_SELECTION=$(IFS=,; printf '%s' "${PLAN_THEMES_SELECTED[*]}"); fi
    PLAN_FILE=$path
    PLAN_LOADED=1
}

plan_apply_overrides() {
    local path=$1
    python3 "$REPO_DIR/lib/installer-modes/plan_overrides.py" "$path" \
        "$SESSION_MODE" "$SESSION_EXPLICIT" "$THEME_SELECTION" "$THEMES_EXPLICIT" \
        "$DEFAULT_ENGINE" "$ENGINE_EXPLICIT" || return 1
    plan_read "$path"
}

# plan_is_default_output_only keeps the loudest promise the summary makes: a run with no
# screen writes the Recommended plan and nothing else, so a flag-driven run installs what
# it always installed and --plain is still there for a person who wants the prompts.
plan_is_default_output_only() {
    [ "${PLAN_LOADED:-0}" -eq 1 ] && [ "$PLAN_PRESET" = "recommended" ]
}

# plan_write_runs writes the plan a run with no screen would have chosen, by asking the
# front end for it. It goes through install_ui.py rather than being spelled out here
# because "the default" must have one definition: two tables would drift, and the one that
# drifted would be the unattended one.
plan_write_for_run() {
    local path tool reason
    path=$(plan_path)
    tool="$REPO_DIR/install_ui.py"
    if ! command -v python3 >/dev/null 2>&1; then
        echo "ERROR: python3 is not installed, and the installer needs it for its plan." >&2
        exit 127
    fi
    if [ ! -f "$tool" ]; then
        echo "ERROR: install_ui.py is missing; this checkout is incomplete." >&2
        exit 2
    fi
    if [ -n "${INSTALL_PRESET:-}" ] && [ -z "$ANSWERS_FILE" ]; then
        local preset_answers
        preset_answers="$(mktemp)" || { echo "ERROR: could not create a temporary answer file." >&2; exit 20; }
        printf 'preset=%s\n' "$INSTALL_PRESET" > "$preset_answers"
        if ! python3 "$tool" --answers "$preset_answers" --plan "$path" \
                --report "$(preflight_collect)" >/dev/null; then
            rm -f -- "$preset_answers"
            echo "ERROR: preset could not be written as a plan." >&2
            exit 2
        fi
        rm -f -- "$preset_answers"
        reason="--preset $INSTALL_PRESET"
    elif [ -n "$ANSWERS_FILE" ]; then
        reason="the answers file"
        if ! python3 "$tool" --answers "$ANSWERS_FILE" --plan "$path" \
                --report "$(preflight_collect)" >/dev/null; then
            echo "ERROR: the answers file was refused; nothing was changed." >&2
            exit 2
        fi
    else
        reason="--yes"
        if ! python3 "$tool" --plan "$path" --report "$(preflight_collect)" >/dev/null; then
            echo "ERROR: the default plan could not be written; nothing was changed." >&2
            exit 2
        fi
    fi
    plan_read "$path" || { echo "ERROR: the plan at $path could not be read back." >&2; exit 2; }
    plan_apply_overrides "$path" || { echo "ERROR: command-line selections are not valid for this plan." >&2; exit 2; }
    chown "$ACTUAL_USER:$ACTUAL_USER" -- "$path" 2>/dev/null || true
    step_note "plan ($reason): preset $PLAN_PRESET, browser $PLAN_BROWSER"
}

# plan_run_wizard opens the front end on this terminal and reads what it wrote.
plan_run_wizard() {
    local path tool
    path=$(plan_path)
    tool="$REPO_DIR/install_ui.py"
    if ! command -v python3 >/dev/null 2>&1 || [ ! -f "$tool" ]; then
        step_note "no python3 or no install_ui.py in this checkout; the questions will be asked"
        return 1
    fi
    mkdir -p -- "$(dirname -- "$path")"
    local -a flags=(--plan "$path" --report "$(preflight_collect)")
    if [ "$ALLOW_DERIVATIVE" -eq 1 ]; then
        flags+=(--allow-derivative)
    fi
    if ! python3 "$tool" "${flags[@]}"; then
        step_fail "the wizard did not finish; nothing was changed"
        echo "Nothing was changed. Run ./install.sh again when you are ready." >&2
        exit 1
    fi
    chown "$ACTUAL_USER:$ACTUAL_USER" -- "$path" 2>/dev/null || true
    plan_read "$path" || { step_fail "the plan the wizard wrote could not be read"; exit 2; }
    plan_apply_overrides "$path" || { step_fail "command-line selections were not valid for the wizard plan"; exit 2; }
    step_note "plan (wizard, $PLAN_PROVENANCE): preset $PLAN_PRESET"
    if [ "$PLAN_PRESET" = "preflight" ]; then
        echo ""
        echo "You chose preflight only, so this run stops here. The report is at:"
        echo "  $(preflight_collect)"
        echo "Nothing was changed."
        exit 0
    fi
    return 0
}

# choose_how_to_answer decides, once, where this run's answers come from: a file, the
# wizard, or the questions. It runs inside the Preflight step, after the checks and before
# the first package step, so nothing is asked on a machine that cannot install.
choose_how_to_answer() {
    if [ "${RESUME_MODE:-0}" -eq 1 ] || [ "${REPAIR_MODE:-0}" -eq 1 ] || [ "${UPDATE_MODE:-0}" -eq 1 ]; then
        local saved_plan
        saved_plan="$(plan_path)"
        if [ -f "$saved_plan" ]; then
            plan_read "$saved_plan" || { echo "ERROR: saved plan is invalid; nothing was changed." >&2; return 1; }
            plan_apply_overrides "$saved_plan" || { echo "ERROR: command-line selections are invalid for the saved plan." >&2; return 1; }
            step_note "using saved plan from $saved_plan; managed steps are replayed safely"
            return 0
        fi
        if [ "${RESUME_MODE:-0}" -eq 1 ]; then
            echo "No saved install plan exists. Run ./install.sh once to create one." >&2
            return 1
        fi
        step_note "no saved plan exists; continuing with the guided/default plan"
    fi
    if [ -n "$ANSWERS_FILE" ] || [ "$ASSUME_YES" -eq 1 ]; then
        plan_write_for_run
        return 0
    fi
    if [ "$PLAIN_UI" -eq 1 ]; then
        step_note "asking the questions, as --plain asks"
        ask_the_questions
        return 0
    fi
    if [ ! -t 0 ]; then
        step_note "stdin is not a terminal, so the questions are not asked"
        plan_write_for_run
        return 0
    fi
    if ! plan_run_wizard; then
        step_note "asking the questions in the terminal instead"
        ask_the_questions
        return 0
    fi
}

# Turn the shell's DDC/CI switch on in a configuration file this installer
# deployed. One key in one table and nothing else touched, which is what
# tools/toml_set_flag.py guarantees: it refuses a file it does not understand
# rather than rewriting it, and the file it edits is one a person may have
# changed since it was deployed.
#
# The key is the shell's own at v5.4.1 -- the table is registered as "brightness"
# (src/config/schema/config_sections.cpp:61), the key as "enable_ddcutil"
# (src/config/schema/config_schema.cpp:488) and its type as `bool enableDdcutil =
# false` (src/config/config_types.h:1594). What this used to write was
# brightness.enableDdcSupport in noctalia/settings.json, which is the v4 file the
# v5 payload does not deploy at all: deploy_configs backs the whole noctalia
# directory up and replaces it with a staged tree that carries config.toml only,
# so the branch never found a file to edit and the step still reported that DDC
# support was on. INS-06.
enable_noctalia_ddc() {
    local target=$1
    if [ ! -f "$target" ]; then
        echo "Warning: $target is not there, so DDC support was not enabled." >&2
        return 1
    fi
    if ! command -v python3 >/dev/null 2>&1; then
        echo "Warning: python3 is not installed, so DDC support was not enabled." >&2
        echo "         Set [brightness] enable_ddcutil = true in $target by hand." >&2
        return 1
    fi
    if python3 "$REPO_DIR/tools/toml_set_flag.py" "$target" brightness enable_ddcutil; then
        chown "$ACTUAL_USER:$ACTUAL_USER" -- "$target" 2>/dev/null || true
        return 0
    fi
    echo "Warning: DDC support could not be written into $target." >&2
    return 1
}

# The Nvidia prompt is the one whose advertised default is a guess, and it is the
# one question the report can answer: an NVIDIA controller is either on the PCI
# bus or it is not. Under --yes the answer comes from there; interactively the
# question is still asked, because a person may know something lspci does not.
nvidia_default() {
    if [ "${ASSUME_YES-0}" -eq 1 ] && [ "$(report_field nvidia)" = "true" ]; then
        printf 'y\n'
    else
        printf 'n\n'
    fi
}

# prompt_nvidia asks the one question the report usually answers. The PCI bus either
# carries an NVIDIA controller or it does not, so a report that read it has already
# answered: only a machine with two vendors on the bus -- an Intel laptop with an NVIDIA
# discrete card, a desktop with an AMD card and one from NVIDIA -- is asked, and even the
# default offered there is the report's best guess.
prompt_nvidia() {
    local nvidia_choice
    INSTALL_NVIDIA_OPTIONAL=0
    if plan_answers; then
        INSTALL_NVIDIA_OPTIONAL=$PLAN_NVIDIA
        if [ "$INSTALL_NVIDIA_OPTIONAL" -eq 1 ]; then
            echo "Nvidia-specific Hyprland options will be enabled (the plan says so)."
        else
            echo "Skipping Nvidia-specific Hyprland options (the plan says so)."
        fi
        return 0
    fi
    if [ "$(report_field gpu_vendor_ambiguous)" != "true" ] \
            && [ "$(report_field graphics_status)" = "Detected" ]; then
        if [ "$(report_field nvidia)" = "true" ]; then
            INSTALL_NVIDIA_OPTIONAL=1
            echo "The checks found an NVIDIA controller; its Hyprland options will be enabled."
        else
            echo "The checks found no NVIDIA controller; its Hyprland options stay off."
        fi
        return 0
    fi
    while true; do
        echo ""
        nvidia_choice=$(read_answer "Are you using an Nvidia GPU? (y/n): " "$(nvidia_default)")
        case "$nvidia_choice" in
            y|Y|yes|YES)
                INSTALL_NVIDIA_OPTIONAL=1
                echo "Nvidia-specific Hyprland options will be enabled."
                return 0
                ;;
            n|N|no|NO)
                INSTALL_NVIDIA_OPTIONAL=0
                echo "Skipping Nvidia-specific Hyprland options."
                return 0
                ;;
            *)
                echo "Please answer 'y' or 'n'."
                ;;
        esac
    done
}

# Validate repo directory
if [ ! -d "$REPO_DIR/.config" ]; then
    echo "ERROR: Script must be run from the repository root directory."
    exit 1
fi

if [ ! -d "$REPO_DIR/.config/hypr" ]; then
    echo "ERROR: Could not find the Hyprland config directory inside your repository at '$REPO_DIR/.config/hypr'."
    exit 1
fi

# --- Pre-flight confirmation ---
#
# This script asks questions, so it needs something to ask them on. Without this
# check a piped run reads its answers out of whatever is on stdin -- `curl ... |
# bash` feeds the rest of the script to the first prompt -- and a run with stdin
# closed reads nothing at all. Both are refused here, before anything privileged
# happens, rather than discovered halfway through a package transaction.
#
# --answers is the second way through, and it answers every question at once without a
# terminal: a run whose choices are in a file has nothing to ask.
if [ ! -t 0 ] && [ "$ASSUME_YES" -ne 1 ] && [ -z "$ANSWERS_FILE" ]; then
    echo "ERROR: this installer asks questions and stdin is not a terminal." >&2
    echo "       Run it from a terminal, or pass --yes to take the default each" >&2
    echo "       prompt advertises, or --answers FILE to answer them all at once." >&2
    echo "       The report needs none of these: --preflight-only." >&2
    exit 2
fi

# The plan, as the questionnaire reads it. Each PLAN_* mirrors one variable the questions
# set, so a plan is read into the same names the answers are typed into. The lists are the
# names install_ui.py may write and this script will act on: a plan is a file, so it is
# data, and a name that is not here is refused by plan_validate rather than installed.
PLAN_FILE=''
PLAN_LOADED=0
PLAN_PRESETS='recommended minimal custom preflight'
PLAN_AUDIO_MODES='none easyeffects dolby'
PLAN_BROWSERS='skip vivaldi brave zen firefox librewolf'
PLAN_SESSIONS='classic dynamic legacy all'
PLAN_ENGINES='classic dynamic'
PLAN_SESSION=classic
PLAN_ENGINE=classic
PLAN_GAMING='steam mangohud protonplus wine winetricks protontricks lutris heroic-games-launcher-bin prismlauncher goverlay mangojuice'
PLAN_PLAYERS='mpv vlc dragon haruna deadbeef rhythmbox elisa'
PLAN_PRESET=''
PLAN_BROWSER='skip'
PLAN_AUDIO_MODE='none'
PLAN_GAMING_SELECTED=()
PLAN_PLAYERS_SELECTED=()
PLAN_THEMES_SELECTED=()
PLAN_THEMES='ember gold-noir violet-dusk forest-mist mauve-eclipse crimson-flow midnight-glass frosted-light aurora crimson-plasma tokyo-night-glass mono-ice'
PLAN_OPTIONAL_ALL=0
PLAN_PRINTER=0
PLAN_BLUETOOTH=0
PLAN_VLC_PLUGINS=0
PLAN_NVIDIA=0
PLAN_ALLOW_DERIVATIVE=0
PLAN_PROVENANCE=''

# ask_the_questions is the whole questionnaire, and it is a function rather than the
# top-level code it used to be for one reason: a run that already has its answers -- from
# the wizard, from --answers, or from --yes -- must not ask them again. The questions
# themselves are unchanged, so a person who passes --plain gets exactly the install that
# existed before the wizard did.
# ask_package_groups is the package half of the questionnaire: printer support, the
# gaming menu, Bluetooth, the audio mode and the players. It is a function so that the
# Minimal preset can return before calling it -- "Minimal" that still walked these menus
# would be asking questions it had just promised not to ask, even if every answer it took
# ended up installing nothing.
ask_package_groups() {
# --- Printer support selection ---
INSTALL_PRINTER_SUPPORT=0
if plan_answers; then
    INSTALL_PRINTER_SUPPORT=$PLAN_PRINTER
elif [ "$DEFAULT_INSTALL" -eq 1 ]; then
    echo "Default selection: skipping printer support."
else
while true; do
    echo ""
    printer_choice=$(read_answer "Do you want printer support? (y/n): " n)
    case "$printer_choice" in
        y|Y|yes|YES)
            INSTALL_PRINTER_SUPPORT=1
            echo "Printer support packages will be installed after gaming packages."
            break
            ;;
        n|N|no|NO)
            INSTALL_PRINTER_SUPPORT=0
            echo "Skipping printer support installation."
            break
            ;;
        *)
            echo "Please answer 'y' or 'n'."
            ;;
    esac
done
fi

# --- Gaming package selection ---
GAMING_SELECTED_PACKAGES=()
if plan_answers; then
    for pkg in "${PLAN_GAMING_SELECTED[@]}"; do
        append_unique_package GAMING_SELECTED_PACKAGES "$pkg"
    done
    if [ "${#GAMING_SELECTED_PACKAGES[@]}" -eq 0 ]; then
        echo "The plan asks for no gaming packages."
    else
        echo "The plan asks for: ${GAMING_SELECTED_PACKAGES[*]}"
    fi
elif [ "$DEFAULT_INSTALL" -eq 1 ]; then
    GAMING_SELECTED_PACKAGES=(
        steam mangohud protonplus wine winetricks protontricks lutris
        heroic-games-launcher-bin prismlauncher
    )
    echo "Default gaming packages selected: ${GAMING_SELECTED_PACKAGES[*]}"
else
while true; do
    echo ""
    echo "Gaming Packages (select one or more):"
    echo "  1. steam"
    echo "  2. mangohud (standalone no gui)"
    echo "  3. protonplus"
    echo "  4. wine"
    echo "  5. winetricks"
    echo "  6. protontricks"
    echo "  7. lutris"
    echo "  8. heroic-games-launcher-bin"
    echo "  9. prismlauncher"
    echo " 10. goverlay"
    echo " 11. mangojuice"
    echo "  a. Install all gaming packages"
    echo "  0. Skip gaming package installation"
    echo ""
    gaming_choices=$(read_answer "Enter your choices (comma or space separated, e.g., 1,2,5 or 1 2 5, or a for all): " "")

    if [ "$gaming_choices" = "0" ] || [ -z "$gaming_choices" ]; then
        echo "Skipping gaming package installation."
        GAMING_SELECTED_PACKAGES=()
        break
    fi

    if [[ "$gaming_choices" =~ ^[aA]$ ]]; then
        gaming_choices="1 2 3 4 5 6 7 8 9 10 11"
    fi

    gaming_choices=$(echo "$gaming_choices" | tr ',' ' ')
    GAMING_SELECTED_PACKAGES=()
    invalid_choice=false

    for choice in $gaming_choices; do
        case "$choice" in
            1) append_unique_package GAMING_SELECTED_PACKAGES steam ;;
            2) append_unique_package GAMING_SELECTED_PACKAGES mangohud ;;
            3) append_unique_package GAMING_SELECTED_PACKAGES protonplus ;;
            4) append_unique_package GAMING_SELECTED_PACKAGES wine ;;
            5) append_unique_package GAMING_SELECTED_PACKAGES winetricks ;;
            6) append_unique_package GAMING_SELECTED_PACKAGES protontricks ;;
            7) append_unique_package GAMING_SELECTED_PACKAGES lutris ;;
            8) append_unique_package GAMING_SELECTED_PACKAGES heroic-games-launcher-bin ;;
            9) append_unique_package GAMING_SELECTED_PACKAGES prismlauncher ;;
            10) append_unique_package GAMING_SELECTED_PACKAGES goverlay ;;
            11) append_unique_package GAMING_SELECTED_PACKAGES mangojuice ;;
            *)
                echo "Invalid choice: $choice"
                invalid_choice=true
                ;;
        esac
    done

    if [ "$invalid_choice" = false ]; then
        echo "Selected gaming packages: ${GAMING_SELECTED_PACKAGES[*]}"
        break
    fi

    echo "Please try again with valid choices."
done
fi

# --- Bluetooth package selection ---
INSTALL_BLUETOOTH_PACKAGES=0
if plan_answers; then
    INSTALL_BLUETOOTH_PACKAGES=$PLAN_BLUETOOTH
    if [ "$INSTALL_BLUETOOTH_PACKAGES" -eq 1 ]; then
        echo "The plan asks for the Bluetooth packages."
    else
        echo "The plan asks for no Bluetooth packages."
    fi
elif [ "$DEFAULT_INSTALL" -eq 1 ]; then
    INSTALL_BLUETOOTH_PACKAGES=1
    echo "Default selection: installing Bluetooth packages."
else
while true; do
    echo ""
    bluetooth_choice=$(read_answer "Do you want to install Bluetooth packages and enable the Bluetooth service? (y/n): " n)
    case "$bluetooth_choice" in
        y|Y|yes|YES)
            INSTALL_BLUETOOTH_PACKAGES=1
            echo "Bluetooth packages will be installed and service will be enabled."
            break
            ;;
        n|N|no|NO)
            INSTALL_BLUETOOTH_PACKAGES=0
            echo "Skipping Bluetooth package installation and service."
            break
            ;;
        *)
            echo "Please answer 'y' or 'n'."
            ;;
    esac
done
fi

# --- Audio mode selection ---
AUDIO_MODE="easyeffects"
if plan_answers; then
    AUDIO_MODE=$PLAN_AUDIO_MODE
    case "$AUDIO_MODE" in
        easyeffects) echo "Audio: EasyEffects, as the plan asks." ;;
        dolby) echo "Audio: the Dolby Atmos profile, as the plan asks." ;;
        *) echo "Audio: nothing extra, as the plan asks." ;;
    esac
elif [ "$DEFAULT_INSTALL" -eq 1 ]; then
    echo "Default selection: using EasyEffects setup."
else
while true; do
    echo ""
    echo "Audio setup option:"
    echo "  0. Skip EasyEffects and Dolby setup"
    echo "  1. EasyEffects (default)"
    echo "  2. Dolby Atmos support"
    audio_choice=$(read_answer "Choose audio option (0-2): " "")
    case "$audio_choice" in
        0)
            AUDIO_MODE="none"
            echo "Skipping EasyEffects and Dolby setup."
            break
            ;;
        1|"")
            AUDIO_MODE="easyeffects"
            echo "Using EasyEffects setup."
            break
            ;;
        2)
            AUDIO_MODE="dolby"
            echo "Dolby Atmos profile will be applied after installation."
            break
            ;;
        *)
            echo "Please enter 0, 1 or 2."
            ;;
    esac
done
fi

# --- Audio/Video player selection ---
AUDIO_VIDEO_PACKAGES=()
INSTALL_VLC_PLUGINS_ALL=0
if plan_answers; then
    for pkg in "${PLAN_PLAYERS_SELECTED[@]}"; do
        append_unique_package AUDIO_VIDEO_PACKAGES "$pkg"
    done
    INSTALL_VLC_PLUGINS_ALL=$PLAN_VLC_PLUGINS
    if [ "${#AUDIO_VIDEO_PACKAGES[@]}" -eq 0 ]; then
        echo "The plan asks for no audio or video players."
    else
        echo "The plan asks for: ${AUDIO_VIDEO_PACKAGES[*]}"
    fi
elif [ "$DEFAULT_INSTALL" -eq 1 ]; then
    AUDIO_VIDEO_PACKAGES=(mpv)
    echo "Default audio/video player selected: mpv"
else
while true; do
    echo ""
    echo "Audio/Video Players (select one or more):"
    echo "  1. mpv (lightweight video player)"
    echo "  2. vlc (versatile media player)"
    echo "  3. dragon (simple KDE video player)"
    echo "  4. haruna (modern KDE video player)"
    echo "  5. deadbeef (modular audio player)"
    echo "  6. rhythmbox (GNOME music player)"
    echo "  7. elisa (lightweight KDE music player)"
    echo "  a. Install all audio/video players"
    echo "  0. Skip audio/video player installation"
    echo ""
    av_choices=$(read_answer "Enter your choices (comma or space separated, e.g., 1,2,5 or 1 2 5, or a for all): " "")
    
    if [ "$av_choices" = "0" ] || [ -z "$av_choices" ]; then
        echo "Skipping audio/video player installation."
        break
    fi

    if [[ "$av_choices" =~ ^[aA]$ ]]; then
        av_choices="1 2 3 4 5 6 7"
    fi
    
    # Convert input to array, handling both comma and space separation
    av_choices=$(echo "$av_choices" | tr ',' ' ')
    
    invalid_choice=false
    for choice in $av_choices; do
        case "$choice" in
            1) append_unique_package AUDIO_VIDEO_PACKAGES mpv ;;
            2) append_unique_package AUDIO_VIDEO_PACKAGES vlc ;;
            3) append_unique_package AUDIO_VIDEO_PACKAGES dragon ;;
            4) append_unique_package AUDIO_VIDEO_PACKAGES haruna ;;
            5) append_unique_package AUDIO_VIDEO_PACKAGES deadbeef ;;
            6) append_unique_package AUDIO_VIDEO_PACKAGES rhythmbox ;;
            7) append_unique_package AUDIO_VIDEO_PACKAGES elisa ;;
            *)
                echo "Invalid choice: $choice"
                invalid_choice=true
                ;;
        esac
    done
    
    if [ "$invalid_choice" = false ]; then
        if [ ${#AUDIO_VIDEO_PACKAGES[@]} -gt 0 ]; then
            echo "Selected packages: ${AUDIO_VIDEO_PACKAGES[*]}"

            for pkg in "${AUDIO_VIDEO_PACKAGES[@]}"; do
                if [ "$pkg" = "vlc" ]; then
                    while true; do
                        echo ""
                        vlc_plugins_choice=$(read_answer "Do you want to install vlc-plugins-all? If you choose no, you will need to install VLC plugins manually later. (y/n): " n)
                        case "$vlc_plugins_choice" in
                            y|Y|yes|YES)
                                INSTALL_VLC_PLUGINS_ALL=1
                                echo "vlc-plugins-all will be installed alongside VLC."
                                break
                                ;;
                            n|N|no|NO)
                                INSTALL_VLC_PLUGINS_ALL=0
                                echo "Skipping vlc-plugins-all. You can install VLC plugins manually later."
                                break
                                ;;
                            *)
                                echo "Please answer 'y' or 'n'."
                                ;;
                        esac
                    done
                    break
                fi
            done
        fi
        break
    fi
    
    echo "Please try again with valid choices."
    AUDIO_VIDEO_PACKAGES=()
done
fi
}

ask_the_questions() {
print_product_banner
echo "This script installs the ${IARCH_PRODUCT_NAME} dotfiles for Hyprland and enables the Chaotic AUR repository. Use only with a fresh install of Hyprland (vanilla Arch Linux). Use at your own risk."
while true; do
    proceed=$(read_answer "Install ${IARCH_PRODUCT_NAME} now? (y/n): " n)
    case "$proceed" in
        y|Y|yes|YES)
            echo "Great! Proceeding with the ${IARCH_PRODUCT_NAME} installation..."
            break
            ;;
        n|N|no|NO)
            echo "Fair enough, Have a nice day."
            exit 0
            ;;
        *)
            echo "Please answer 'y' or 'n'."
            ;;
    esac
done

prompt_nvidia

DEFAULT_INSTALL=0
# Minimal is not "the same menus with nothing ticked": it installs the session and its
# dependencies and stops before any package question, which is what the preset promises
# on the screen that asked. Every package list below stays empty and the browser unset.
MINIMAL_INSTALL=0
if plan_answers; then
    # One question instead of eight: the preset decided which of the groups below runs,
    # and a Custom plan gets the menus with its own answers already ticked.
    case "$PLAN_PRESET" in
        recommended|preflight) DEFAULT_INSTALL=1 ;;
        minimal) MINIMAL_INSTALL=1 ;;
        custom) ;;  # Custom is "neither of the two below", decided where they are read.
    esac
    echo "Preset: $PLAN_PRESET."
else
# The one question that replaces eight. Everything below is decided by the answer: a
# Recommended run installs the session, a browser and the six optional apps and asks
# nothing else; a Minimal run installs the session and stops; a Custom run walks the
# package menus. The old question was "use the default installation options? (y/n)",
# which asked a person to predict what the default was.
while true; do
    echo ""
    echo "Choose one install option:"
    echo "  1. Recommended (default)  the session, a browser, the six optional apps"
    echo "  2. Minimal                the session and its dependencies only"
    echo "  3. Custom                 choose every package group yourself"
    preset_choice=$(read_answer "Option [1-3, default 1]: " 1)
    case "$preset_choice" in
        1|"")
            DEFAULT_INSTALL=1
            echo "Recommended: the session, a browser and the six optional apps."
            echo "Nothing below is asked; the options not listed are declined, not assumed."
            break
            ;;
        2)
            MINIMAL_INSTALL=1
            echo "Minimal: the session and its dependencies, and nothing else."
            break
            ;;
        3)
            echo "Custom: every group is yours to choose."
            break
            ;;
        *)
            echo "Please enter 1, 2 or 3."
            ;;
    esac
done
fi

# Minimal installs the session and its dependencies and stops: no menus, no extras,
# no browser, and the audio stack left alone. The preset screen promised exactly this.
if [ "$MINIMAL_INSTALL" -eq 1 ]; then
    AUDIO_MODE="none"
    AUDIO_VIDEO_PACKAGES=()
    SELECTED_OPTIONAL_PACKAGES=()
    BROWSER_CHOICE=6
    echo "Minimal: the session and its dependencies only; no package group is chosen."
    return 0
fi

ask_package_groups
prompt_optional_packages
# Recommended's browser is Brave, and it is named here rather than asked: the preset
# screen already said "a browser". A plan or a Custom run gets the menu, and both of
# those paths answer inside prompt_browser_installation.
if plan_answers; then
    prompt_browser_installation
elif [ "$DEFAULT_INSTALL" -eq 1 ]; then
    BROWSER_CHOICE=2
    echo "Default selection: Brave Browser."
else
    prompt_browser_installation
fi
} # ask_the_questions

#: Two of the names below are here because a key binds them, and a bind that calls a
#: program nothing installs is a key that does nothing. The failure is quiet by design of
#: the compositor: it spawns one string through /bin/sh -c, so the only report is a
#: "command not found" in a log nobody is reading.
#:
#:   wireplumber    extra, 0.5.19-1, MIT, verified against the Arch package search JSON
#:                  API on 2026-11-09. It provides `wpctl`, which is what
#:                  scripts/iarch-audio.sh drives for the two volume steps and the two
#:                  mutes, and it conflicts pipewire-media-session while providing
#:                  pipewire-session-manager -- so it is the session manager and not an
#:                  extra one. pipewire itself arrives as a dependency rather than being
#:                  named here: scripts/iarch-healthcheck.sh already asks whether the
#:                  pipewire, pipewire-pulse and wireplumber user units are active, and
#:                  naming pipewire-pulse in this array would put the installer into
#:                  pulseaudio's conflict on a machine that still has it, for a socket
#:                  this session was already expected to have.
#:   brightnessctl  extra, 0.5.1-3, MIT, verified the same way on the same day, and it
#:                  needs no privilege on this distribution: Arch's own PKGBUILD builds it
#:                  with `make ENABLE_SYSTEMD=1`, which is the build whose non-root `set`
#:                  falls back to logind's Session.SetBrightness instead of asking for
#:                  root, so there is no setuid bit to grant and no `video` group to add
#:                  (the one group this installer grants is `i2c`, for DDC).
#:
#: The two XF86 volume keys used to call `pamixer`, which no step of this installer ever
#: installed and which no package array named; that is TP-11 in docs/UNVERIFIED.md, and
#: the keys now call wpctl through scripts/iarch-audio.sh instead.
# Define the list of packages to install using pacman
PACKAGES=(
    python-gobject gtk4 libadwaita adwaita-icon-theme python-pillow python-jinja python-jsonschema ffmpeg noto-fonts noto-fonts-cjk noto-fonts-extra # iArch Settings/media/fonts runtime
    # Core Components
    greetd                    # Login manager daemon for Noctalia Greeter
    polkit-gnome              # PolicyKit authentication agent
    gnome-keyring             # Credential storage  
    hyprlock                  # Locks screen, obviously. 
    hypridle                  # Turns off screen after set time
    pavucontrol               # PulseAudio/PipeWire volume control
    wireplumber               # PipeWire session manager; provides wpctl
    brightnessctl             # sysfs backlight control for the brightness keys
    playerctl                 # Media player controller
    # Part 3's two optional tools, from their documented interfaces rather than from a
    # package database: TP-21 in docs/UNVERIFIED.md records that neither was resolved
    # per distribution. Both degrade honestly when absent.
    cliphist                  # Clipboard history for the launcher's ; mode
    # cliphist is a *watcher*, not a clipboard: it stores what `wl-paste --watch`
    # hands it and restores through `wl-copy`, so without these two the `;` mode has
    # a history binary it cannot feed. TP-21 named cliphist alone and missed its one
    # hard dependency, which is the kind of gap a package list hides until somebody
    # presses the key.
    wl-clipboard              # wl-copy / wl-paste: what cliphist stores and restores through
    hyprpicker                # Colour picker and magnifier lens for the OSD
    libnotify                 # notify-send, which iarch-doctor's notify test and the scripts use
    wlsunset                  # Nightlight for quickshell
    fish                      # Shell
    fastfetch                 # System Info Display
    satty                     # Screenshot annotation tool
    grim                      # Screenshot utility for wayland
    slurp                     # Screenshot selector for region
    hyprshot                  # Screenshot selector region - this is a standalone app
    gedit                     # Gnome Advanced Text Editor
    nwg-look                  # Look and feel configuration
    nwg-displays              # Configure Monitors 
    kitty-shell-integration   # Kitty terminal shell integration
    kitty-terminfo            # Terminfo for Kitty
    xdg-desktop-portal-gtk    # GTK implementation of xdg-desktop-portal
    xdg-user-dirs             # Manage user directories
    thunar                    # File Manager  
    thunar-media-tags-plugin  # Media tags plugin for Thunar
    thunar-shares-plugin      # Shares plugin for Thunar
    thunar-vcs-plugin         # VCS integration plugin for Thunar
    thunar-volman             # Volume management plugin for Thunar
    thunar-archive-plugin     # Archive plugin for Thunar
    update-grub               # Update GRUB bootloader
    gcolor3                   # Color picker
    gnome-calculator          # Math n stuff...
    tumbler                   # Thumbnailer
    hyprland-protocols        # Protocols for Hyprland
    power-profiles-daemon     # Power profile management
    file-roller               # Archive manager
    starship                  # Shell prompt
    unrar                     # RAR archive support
    unzip                     # ZIP archive support
    7zip                      # 7z archive support
    cava                      # Audio visualizer
    flatpak                   # Application sandbox and package manager
    gnome-disk-utility        # Disk Management
    libopenraw                # Lib for Tumbler
    libgsf                    # Lib for Tumbler
    poppler-glib              # Lib for Tumbler
    ffmpegthumbnailer         # Lib for Tumbler 
    freetype2                 # Lib for Tumbler
    libgepub                  # Lib for Tumbler
    gvfs                      # Needed for Thunar to see drives
    gvfs-afc                  # Apple Device Support
    gvfs-mtp                  # Android/MTP Device Support
    gvfs-smb                  # SMB Support 
    ntfs-3g                   # NTFS filesystem support
    dosfstools                # DOS filesystem utilities
    exfatprogs                # exFAT filesystem support
    yay                       # AUR Helper
    base-devel                # Build package
    clang                     # Build package
    cmake                     # Cross-platform build system
    go                        # Go programming language compiler
    rust                      # Rust programming language compiler
    pkgconf                   # Package config system
    meson                     # Modern build system
    ninja                     # Small build system focused on speed
    matugen                   # Color Generation
    adw-gtk-theme             # Libadwaita theme
    loupe                     # Image viewer
    cpupower                  # CPU frequency scaling utilities
    upower                    # Power management service
    gpu-screen-recorder       # Screen Recorder
    qt6-base                  # Qt6 base libraries and tools
    qt6ct                     # Qt Settings
    noto-fonts-emoji          # Fonts
    ttf-dejavu                # Fonts
    ttf-symbola               # Fonts
    gst-plugins-good          # Gstreamer Plugins 
    gst-plugins-ugly          # Gstreamer Plugins
    gst-libav                 # Gstreamer Plugins
    qt6-websockets            # Websocket
    os-prober                 # Os prober for Grub
    stb                       # Build Package for Noctalia V5
    imagemagick               # Image display
    noctalia                  # Noctalia
)

#: Icon and cursor themes, installed by their own step and through yay. Two
#: reasons, neither of which a package list can show on its own:
#:
#:   * Not one of these is a session dependency. A theme a mirror does not carry
#:     leaves the desktop on its fallback theme; that is a cosmetic gap, not a
#:     broken install. They were in the fatal core array above, where a single
#:     missing name aborted everything that came after it.
#:   * Two of the names are not in Arch's own repositories at all. Checked against
#:     the package search JSON API on 2026-11-09, `bibata-cursor-theme` and
#:     `papirus-folders` both return zero results, so pacman can only ever find
#:     them in a third-party repository. yay searches the repositories and the
#:     AUR in one pass (yay(8): -N/--repo, -a/--aur), which is why this step uses
#:     it even for the packages that are not from the AUR.
ICON_PACKAGES=(
    papirus-icon-theme        # extra, 20260801-1, GPL-3.0 (verified 2026-11-09)
    yaru-icon-theme           # an alternative the presets offer
    humanity-icon-theme       # an alternative the presets offer
)

#: The cursor theme the presets name, as a package whose existence and licence
#: were read out of the AUR's own RPC interface on 2026-11-09: version 2.0.7-1,
#: GPL-3.0-or-later, and it both Provides and Conflicts `bibata-cursor-theme`.
#: That last pair is why the step below checks for either name before installing:
#: a machine that built the source package already has the cursor theme, and
#: handing it the binary one would be a conflict, not an upgrade.
CURSOR_PACKAGE='bibata-cursor-theme-bin'

#: Colour-matched folder icons for Papirus. Not in Arch's repositories, and the
#: repository that does carry it could not be confirmed from here, so it is
#: fetched on its own: TP-20 in docs/UNVERIFIED.md, and one unverifiable name
#: must not take the verified ones down with it.
FOLDER_ICONS_PACKAGE='papirus-folders'

# Audio stack is selected at runtime.
if [ "$AUDIO_MODE" = "easyeffects" ]; then
    PACKAGES+=(
        easyeffects               # Audio Effects
        lsp-plugins-lv2           # Easyeffects Plugins
        calf                      # Easyeffects Plugins
    )
fi

OPTIONALPKG=(
    upscayl-desktop-git       # Upscaler for images on the fly
    video-downloader          # Download videos on your system, avoid sketchy websites! Yipee!
    mission-center            # Task Manager, Sleek
    obsidian                  # Markdown Text Editor
    obs-studio-stable         # OBS Streaming Software
    visual-studio-code-bin    # Visual Studio Code editor
)

# Descriptions for optional packages
declare -A OPTIONALPKG_DESC=(
    [upscayl-desktop-git]="Image upscaler (desktop GUI)"
    [video-downloader]="Download videos locally from various sources"
    [mission-center]="Sleek task manager / system monitor"
    [obsidian]="Markdown text editor"
    [obs-studio-stable]="OBS streaming and recording software"
    [visual-studio-code-bin]="Visual Studio Code editor"
)

SELECTED_OPTIONAL_PACKAGES=()
BROWSER_CHOICE=6

# --- Color Functions ---
disable_colors() {
    unset ALL_OFF BOLD BLUE GREEN RED YELLOW CYAN MAGENTA
}

enable_colors() {
    if tput setaf 0 &>/dev/null; then
        ALL_OFF="$(tput sgr0)"
        BOLD="$(tput bold)"
        RED="${BOLD}$(tput setaf 1)"
        GREEN="${BOLD}$(tput setaf 2)"
        YELLOW="${BOLD}$(tput setaf 3)"
        BLUE="${BOLD}$(tput setaf 4)"
        MAGENTA="${BOLD}$(tput setaf 5)"
        CYAN="${BOLD}$(tput setaf 6)"
    else
        ALL_OFF="\e[0m"
        BOLD="\e[1m"
        RED="${BOLD}\e[31m"
        GREEN="${BOLD}\e[32m"
        YELLOW="${BOLD}\e[33m"
        BLUE="${BOLD}\e[34m"
        MAGENTA="${BOLD}\e[35m"
        CYAN="${BOLD}\e[36m"
    fi
    # shellcheck disable=SC2034  # palette entries are defined together; not all are used
    readonly ALL_OFF BOLD BLUE GREEN RED YELLOW CYAN MAGENTA
}

if [[ -t 2 && ! ${NO_COLOR+x} && "${PLAIN_UI:-0}" -eq 0 ]]; then
    enable_colors
else
    disable_colors
fi
if [ "${PLAIN_UI:-0}" -eq 0 ] && [ -z "${NO_COLOR:-}" ] && locale charmap 2>/dev/null | grep -qi 'UTF-8'; then
    MARK_OK='✓' MARK_SKIP='–' MARK_FAIL='✗' MARK_NOTE='•'
else
    MARK_OK='+' MARK_SKIP='-' MARK_FAIL='!' MARK_NOTE='-'
fi

# --- Chaotic-AUR Functions ---
print_header() {
    echo ""
    printf "${CYAN}${BOLD}   Chaotic-AUR Repository Setup${ALL_OFF}\n"
    printf "${YELLOW}${BOLD}   'The Fast Lane!'${ALL_OFF}\n"
    echo ""
}

# The palette and the rule for when it is used come from lib/iarch-common.sh;
# these three keep this file's own glyphs and its own names.
msg() {
    printf '%s\u25b6%s %s%s%s\n' "$GREEN" "$ALL_OFF" "$BOLD" "$1" "$ALL_OFF" >&2
}

info() {
    printf '%s  \u2022%s %s%s\n' "$YELLOW" "$ALL_OFF" "$1" "$ALL_OFF" >&2
}

error() {
    printf '%s  \u2717%s %s%s\n' "$RED" "$ALL_OFF" "$1" "$ALL_OFF" >&2
}

# --- Wizard scaffolding ---
# An installer is a sequence of steps a person watches, and the two ways it
# fails them are silence and ambiguity: nothing on screen for a minute, and then
# no way to tell afterwards what ran, what was skipped and what broke. So every
# step is numbered against a total that is written down here, announces itself
# before it starts, and ends with exactly one verdict. A step with nothing to do
# is skipped *out loud*, because a skipped step and a step that never ran look
# identical on a screen that says nothing.
#
# None of these functions puts a variable in a printf format string. A package
# name, a path or a person's choice can contain a percent sign, and in a format
# string that is a formatting error rather than text.
#
# This script exports LANG=C, so ${#var} counts bytes there, not columns: the
# banner builds its rule by replacing spaces in a padded field instead of
# measuring a string of box-drawing characters. The lines it pads are ASCII for
# the same reason.
#
# STEP_TOTAL is a literal, and tests/test_installer_wizard.py counts the
# step_begin calls in this file and refuses to let the two disagree.
STEP_TOTAL=30
STEP_NUMBER=0
STEP_TITLE=''
STEP_VERDICT='ok'
STEP_REASON=''
STEP_OK_COUNT=0
STEP_SKIP_COUNT=0
STEP_FAILED_STEPS=()

step_begin() {
    STEP_NUMBER=$((STEP_NUMBER + 1))
    STEP_TITLE="$1"
    STEP_VERDICT='ok'
    STEP_REASON=''
    printf '\n%s[%2d/%d]%s %s%s%s\n' \
        "$CYAN" "$STEP_NUMBER" "$STEP_TOTAL" "$ALL_OFF" "$BOLD" "$STEP_TITLE" "$ALL_OFF" >&2
}

# step_skip REASON and step_fail REASON record a verdict; finish_step prints it.
# A step function calls one of them and returns, so numbering stays in one place.
step_skip() {
    STEP_VERDICT='skip'
    STEP_REASON="${1-nothing to do}"
}

step_fail() {
    STEP_VERDICT='fail'
    STEP_REASON="${1-failed}"
}

step_note() {
    printf '%s   %s%s %s\n' "$BLUE" "${MARK_NOTE:-•}" "$ALL_OFF" "$1" >&2
}

#: Why each failed step failed, keyed by its title. `step_fail` writes one; the summary
#: reads them so the reason survives as far as the person who has to act on it.
declare -A STEP_FAILURE_REASONS=()

save_step_checkpoint() {
    [ -n "${ACTUAL_USER_HOME:-}" ] || return 0
    local state="$ACTUAL_USER_HOME/.local/state/iarch/install-progress.json"
    sudo -u "$ACTUAL_USER" env HOME="$ACTUAL_USER_HOME" python3 - "$state" "$STEP_NUMBER" "$STEP_TITLE" "$STEP_VERDICT" <<'PY' >/dev/null 2>&1 || true
import json, os, sys, tempfile
from pathlib import Path
path = Path(sys.argv[1])
path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
fd, name = tempfile.mkstemp(prefix=".install-progress-", dir=path.parent)
with os.fdopen(fd, "w", encoding="utf-8") as stream:
    json.dump({"version": 1, "last_step": int(sys.argv[2]), "title": sys.argv[3], "verdict": sys.argv[4]}, stream)
    stream.write("\\n")
    stream.flush()
    os.fsync(stream.fileno())
os.chmod(name, 0o600)
os.replace(name, path)
PY
}

finish_step() {
    case "$STEP_VERDICT" in
        ok)
            STEP_OK_COUNT=$((STEP_OK_COUNT + 1))
            printf '%s   %s%s done\n' "$GREEN" "${MARK_OK:-✓}" "$ALL_OFF" >&2
            ;;
        skip)
            STEP_SKIP_COUNT=$((STEP_SKIP_COUNT + 1))
            printf '%s   %s%s skipped: %s\n' "$YELLOW" "${MARK_SKIP:-–}" "$ALL_OFF" "$STEP_REASON" >&2
            ;;
        *)
            STEP_FAILED_STEPS+=("$STEP_TITLE")
            STEP_FAILURE_REASONS["$STEP_TITLE"]=$STEP_REASON
            printf '%s   %s%s failed: %s\n' "$RED" "${MARK_FAIL:-✗}" "$ALL_OFF" "$STEP_REASON" >&2
            ;;
    esac
    save_step_checkpoint
}

wizard_banner() {
    local width=58 version rule line unicode=1
    version=$(cat "$REPO_DIR/VERSION" 2>/dev/null) || version='unknown'
    if [ "${PLAIN_UI:-0}" -eq 1 ] || [ -n "${NO_COLOR:-}" ] || ! locale charmap 2>/dev/null | grep -qi 'UTF-8'; then unicode=0; fi
    printf -v rule '%*s' "$width" ''
    if [ "$unicode" -eq 1 ]; then
        rule=${rule// /─}
        printf '\n%s  ╭%s╮%s\n' "$CYAN" "$rule" "$ALL_OFF" >&2
        for line in "$IARCH_PRODUCT_NAME" "$IARCH_PRODUCT_TAGLINE" "installer v$version / $STEP_TOTAL steps / user $ACTUAL_USER"; do
            printf '%s  │%s %-*s%s│%s\n' "$CYAN" "$BOLD" "$((width - 1))" "${line:0:width - 2}" "$ALL_OFF" "$ALL_OFF" >&2
        done
        printf '%s  ╰%s╯%s\n\n' "$CYAN" "$rule" "$ALL_OFF" >&2
    else
        rule=${rule// /-}
        printf '\n  +%s+\n' "$rule" >&2
        for line in "$IARCH_PRODUCT_NAME" "$IARCH_PRODUCT_TAGLINE" "installer v$version / $STEP_TOTAL steps / user $ACTUAL_USER"; do
            printf '  | %-*s|\n' "$((width - 1))" "${line:0:width - 2}" >&2
        done
        printf '  +%s+\n\n' "$rule" >&2
    fi
}

# next_command NAME prints the one command that retries a failed step, or nothing when
# the step has no safe retry. The point of it is that a failure summary ending in "these
# steps did not finish" tells a person what happened and leaves them to work out what to
# do; a summary that names the command does the second half too.
#
# The commands are the step's own, not a copy: `run_step "X" install_y` is retried by
# running `install.sh` again, because every step is idempotent (`--needed`, the backups,
# the manifest) and a second full run is the one sequence this installer has tested. The
# two exceptions are the ones a rerun cannot fix on its own, and they say what to do
# instead.
next_command() {
    case "$1" in
        Preflight)
            printf './install.sh --preflight-only\n'
            ;;
        "yay (package path)"|"Chaotic-AUR repository")
            printf 'check the network, then ./install.sh again\n'
            ;;
        "Core packages")
            printf 'sudo pacman -Syu, then ./install.sh again\n'
            ;;
        "Login manager")
            printf 'sudo systemctl status greetd, then ./install.sh again\n'
            ;;
        *)
            printf './install.sh again (every step is safe to re-run)\n'
            ;;
    esac
}

wizard_summary() {
    printf '\n%s  the run, in numbers%s\n' "$BOLD" "$ALL_OFF" >&2
    printf '   %s%s%s %d done   %s%s%s %d skipped   %s%s%s %d failed\n' \
        "$GREEN" "${MARK_OK:-✓}" "$ALL_OFF" "$STEP_OK_COUNT" \
        "$YELLOW" "${MARK_SKIP:-–}" "$ALL_OFF" "$STEP_SKIP_COUNT" \
        "$RED" "${MARK_FAIL:-✗}" "$ALL_OFF" "${#STEP_FAILED_STEPS[@]}" >&2
    if ((${#STEP_FAILED_STEPS[@]})); then
        local name
        printf '\n  %sThese steps did not finish:%s\n' "$RED" "$ALL_OFF" >&2
        # Each failure gets four lines and no more: what failed, why (the step's own
        # reason, verbatim, because it was written by the thing that knows), what is
        # still safe, and the command that retries it. A list of names is not a summary.
        for name in "${STEP_FAILED_STEPS[@]}"; do
            printf '\n  %s%s %s%s\n' "$RED" "${MARK_FAIL:-✗}" "$name" "$ALL_OFF" >&2
            if [ -n "${STEP_FAILURE_REASONS[$name]:-}" ]; then
                printf '      why: %s\n' "${STEP_FAILURE_REASONS[$name]}" >&2
            fi
            printf '      safe: nothing this step half-wrote was left in place; the files\n' >&2
            printf '            and services that were already working are untouched.\n' >&2
            printf '      next: %s' "$(next_command "$name")" >&2
        done
        printf '\n  Configuration already deployed stays deployed. A second run installs\n' >&2
        printf '  nothing that is already current, and backs up anything it replaces.\n' >&2
        # A run that stopped is the run whose paperwork matters most, and this is
        # the only place a stopped run can print it: the manifest path at the end
        # of the main flow is never reached when a fatal step exits first.
        failed_run_report
        return 1
    fi
    return 0
}

check_if_chaotic_repo_was_added() {
    grep -q "chaotic-aur" /etc/pacman.conf
}

ensure_multilib_repo_enabled() {
    msg "Ensuring multilib repository is enabled.."

    local pacman_conf="/etc/pacman.conf"

    if grep -Eq '^[[:space:]]*\[multilib\][[:space:]]*$' "$pacman_conf"; then
        info "multilib is already enabled"
        return
    fi

    if grep -Eq '^[[:space:]]*#[[:space:]]*\[multilib\][[:space:]]*$' "$pacman_conf"; then
        info "Found commented multilib block, enabling it"
        sed -i '/^[[:space:]]*#[[:space:]]*\[multilib\][[:space:]]*$/,/^[[:space:]]*#[[:space:]]*Include[[:space:]]*=[[:space:]]*\/etc\/pacman\.d\/mirrorlist[[:space:]]*$/ s/^[[:space:]]*#[[:space:]]*//' "$pacman_conf"
    else
        info "multilib block not found, appending it"
        {
            echo ""
            echo "[multilib]"
            echo "Include = /etc/pacman.d/mirrorlist"
        } >> "$pacman_conf"
    fi

    msg "Done configuring multilib repository"
}

reorder_pacman_conf() {
    msg "Ensuring correct repository order in pacman.conf.."
    
    local pacman_conf="/etc/pacman.conf"
    # Kept in a variable the failed-run report can read, so the report names the file
    # that exists rather than a pattern that describes where one would be.
    PACMAN_CONF_BACKUP="/etc/pacman.conf.bak.$(date +%s)"
    
    info "Backup current config"
    cp "$pacman_conf" "$PACMAN_CONF_BACKUP"
    
    # Remove any existing Chaotic-AUR entries
    sed -i '/^\[chaotic-aur\]/,/^$/d' "$pacman_conf"
    
    # Add Chaotic-AUR at the end
    echo "" >> "$pacman_conf"
    echo "[chaotic-aur]" >> "$pacman_conf"
    echo "Include = /etc/pacman.d/chaotic-mirrorlist" >> "$pacman_conf"
    
    info "Chaotic-AUR positioned at the end of pacman.conf"
    msg "Done configuring repository order"
}

install_chaotic_aur() {
    msg "Installing Chaotic-AUR repository.."
    printf "${CYAN}${BOLD}  🔑 Adding Chaotic-AUR GPG key...${ALL_OFF}\n"

    info "Adding Chaotic-AUR GPG key"
    if ! pacman-key --recv-key 3056513887B78AEB --keyserver keyserver.ubuntu.com; then
        error "Failed to fetch Chaotic-AUR GPG key"
        return 1
    fi

    if ! pacman-key --lsign-key 3056513887B78AEB; then
        error "Failed to locally sign the Chaotic-AUR GPG key"
        return 1
    fi

    printf "${CYAN}${BOLD}  📦 Installing Chaotic-AUR packages...${ALL_OFF}\n"
    info "Installing Chaotic-AUR keyring and mirrorlist"
    # The two packages come from the Chaotic CDN by URL, which is the one place in this
    # script a target is not a name in an array -- so it cannot go through
    # lib/packages.sh, whose whole premise is that it reads the state of a name. The
    # loop is here because the two installs are the same install twice.
    local pkg
    for pkg in chaotic-keyring chaotic-mirrorlist; do
        if ! pacman -U --noconfirm "https://cdn-mirror.chaotic.cx/chaotic-aur/$pkg.pkg.tar.zst"; then
            error "Failed to install $pkg"
            return 1
        fi
    done

    msg "Done installing Chaotic-AUR repository."
}

create_chaotic_mirrorlist() {
    msg "Creating Chaotic-AUR mirrorlist file.."
    
    if [[ ! -f /etc/pacman.d/chaotic-mirrorlist ]] || [[ ! -s /etc/pacman.d/chaotic-mirrorlist ]]; then
        info "Creating chaotic-mirrorlist"
        cat > /etc/pacman.d/chaotic-mirrorlist << 'EOF'
# Chaotic-AUR Mirrorlist
Server = https://cdn-mirror.chaotic.cx/chaotic-aur/$arch
Server = https://geo-mirror.chaotic.cx/chaotic-aur/$arch
EOF
    fi
    
    msg "Done creating mirrorlist file"
}

setup_chaotic_aur() {
    print_header
    msg "Setting up Chaotic-AUR repository.."

    ensure_multilib_repo_enabled
    
    if check_if_chaotic_repo_was_added; then
        info "Chaotic-AUR repo is already installed!"
        info "Skipping installation steps"
    else
        if ! install_chaotic_aur; then
            return 1
        fi
        create_chaotic_mirrorlist
    fi
    
    reorder_pacman_conf
    
    echo ""
    printf "${GREEN}${BOLD}  ✓ SUCCESS${ALL_OFF}\n"
    printf "${GREEN}  Chaotic-AUR repository setup completed successfully!${ALL_OFF}\n"
    printf "${GREEN}  Repository is now positioned at the end of pacman.conf${ALL_OFF}\n"
    echo ""
    
    msg "Refreshing pacman mirrors..."
    pacman -Syy
    
    if [ $? -ne 0 ]; then
        echo "Warning: Failed to refresh pacman mirrors."
    fi
}

# --- Main Installation Functions ---

# Keep existing applications unless the user explicitly opts in to removal.
remove_conflicting_packages() {
    local candidates=()
    local package

    for package in dolphin polkit-kde-agent vim; do
        if pacman -Q "$package" >/dev/null 2>&1; then
            candidates+=("$package")
        fi
    done

    if [ "${#candidates[@]}" -eq 0 ]; then
        echo "No optional conflicting packages are installed; nothing to remove."
        return 0
    fi

    echo "These packages may overlap with the selected defaults: ${candidates[*]}"
    echo "They will be preserved unless you explicitly approve removal."
    remove_choice=$(read_answer "Remove these packages and their unused dependencies? (y/N): " n)
    case "$remove_choice" in
        y|Y|yes|YES)
            if pacman -Rns --noconfirm -- "${candidates[@]}"; then
                echo "Requested package removal completed."
            else
                echo "Warning: package removal failed; continuing without removing them."
            fi
            ;;
        *)
            echo "Keeping all existing packages."
            ;;
    esac
}

install_gaming_packages() {
    if [ ${#GAMING_SELECTED_PACKAGES[@]} -eq 0 ]; then
        step_skip "no gaming packages selected"
        return 0
    fi

    for pkg in "${GAMING_SELECTED_PACKAGES[@]}"; do
        case "$pkg" in
            mangohud)
                append_unique_package GAMING_SELECTED_PACKAGES lib32-mangohud
                ;;
            prismlauncher)
                append_unique_package GAMING_SELECTED_PACKAGES jdk21-openjdk
                ;;
        esac
    done

    # pacman still prints its own summary and waits for a person here: this is
    # the one list the installer has always left interactive, because the choices
    # were made a minute ago in a menu and a second look is cheap.
    if ! packages_install_review "gaming packages" "${GAMING_SELECTED_PACKAGES[@]}"; then
        step_fail "some gaming packages did not install"
    fi
}

install_printer_support_packages() {
    if [ "$INSTALL_PRINTER_SUPPORT" -ne 1 ]; then
        step_skip "printer support not selected"
        return 0
    fi

    local printer_packages=(
        hspell libvoikko hunspell aspell nuspell reflector pinta lib32-libpulse ttf-ms-fonts
        cups cups-filters cups-pdf hplip gutenprint system-config-printer
        foomatic-db-gutenprint-ppds foomatic-db-nonfree-ppds foomatic-db-ppds
        foomatic-db-nonfree foomatic-db foomatic-db-engine
        python-pyqt5 python-reportlab python-pyqt6
    )
    if ! packages_install "printer support" "${printer_packages[@]}"; then
        step_fail "some printer support packages did not install"
    fi

    step_note "enabling and starting CUPS"
    if ! systemctl enable --now cups; then
        step_note "warning: the CUPS service did not start"
    fi
}

install_bluetooth_packages() {
    if [ "$INSTALL_BLUETOOTH_PACKAGES" -ne 1 ]; then
        step_skip "bluetooth not selected"
        return 0
    fi

    if ! packages_install "bluetooth" bluez bluez-utils blueman; then
        step_fail "some bluetooth packages did not install"
    fi

    step_note "enabling the bluetooth service"
    if ! systemctl enable bluetooth; then
        step_note "warning: the bluetooth service did not enable"
    fi
}

install_audio_video_packages() {
    if [ ${#AUDIO_VIDEO_PACKAGES[@]} -eq 0 ]; then
        step_skip "no audio or video players selected"
        return 0
    fi

    local selected=("${AUDIO_VIDEO_PACKAGES[@]}")
    if [ "$INSTALL_VLC_PLUGINS_ALL" -eq 1 ]; then
        selected+=(vlc-plugins-all)
    fi
    if ! packages_install "audio and video players" "${selected[@]}"; then
        step_fail "some audio or video packages did not install"
    fi
}

# Function to prompt optional package selection
prompt_optional_packages() {
    local optional_choices
    local pkg
    local desc
    local choice
    local pkg_index
    local invalid_choice
    local menu_index

    echo -e "\n--- Optional Packages Installation ---"

    if plan_answers; then
        SELECTED_OPTIONAL_PACKAGES=()
        if [ "$PLAN_OPTIONAL_ALL" -eq 1 ]; then
            SELECTED_OPTIONAL_PACKAGES=("${OPTIONALPKG[@]}")
            append_unique_package SELECTED_OPTIONAL_PACKAGES luajit
            echo "The plan asks for all six optional apps."
        else
            echo "The plan asks for no optional apps."
        fi
        return 0
    fi

    if [ "$DEFAULT_INSTALL" -eq 1 ]; then
        SELECTED_OPTIONAL_PACKAGES=("${OPTIONALPKG[@]}")
        append_unique_package SELECTED_OPTIONAL_PACKAGES luajit
        echo "Default selection: installing all optional packages."
        return 0
    fi

    while true; do
        echo "Choose one or more optional packages:"
        menu_index=1
        for pkg in "${OPTIONALPKG[@]}"; do
            desc="${OPTIONALPKG_DESC[$pkg]}"
            if [ -n "$desc" ]; then
                echo "  $menu_index. $pkg ($desc)"
            else
                echo "  $menu_index. $pkg"
            fi
            menu_index=$((menu_index + 1))
        done
        echo "  0. Skip optional package installation"
        echo "  a. Install all optional packages"
        echo ""

        optional_choices=$(read_answer "Enter your choices (comma or space separated, e.g., 1,2 or 1 2, or a for all): " "")

        if [ "$optional_choices" = "0" ] || [ -z "$optional_choices" ]; then
            echo "Skipping optional package installation."
            SELECTED_OPTIONAL_PACKAGES=()
            return 0
        fi

        if [[ "$optional_choices" =~ ^[aA]$ ]]; then
            optional_choices=$(seq -s ' ' 1 "${#OPTIONALPKG[@]}")
        fi

        optional_choices=$(echo "$optional_choices" | tr ',' ' ')
        SELECTED_OPTIONAL_PACKAGES=()
        invalid_choice=false

        for choice in $optional_choices; do
            if ! [[ "$choice" =~ ^[0-9]+$ ]]; then
                echo "Invalid choice: $choice"
                invalid_choice=true
                continue
            fi

            if [ "$choice" -lt 1 ] || [ "$choice" -gt "${#OPTIONALPKG[@]}" ]; then
                echo "Invalid choice: $choice"
                invalid_choice=true
                continue
            fi

            pkg_index=$((choice - 1))
            append_unique_package SELECTED_OPTIONAL_PACKAGES "${OPTIONALPKG[$pkg_index]}"
        done

        if [ "$invalid_choice" = false ]; then
            for pkg in "${SELECTED_OPTIONAL_PACKAGES[@]}"; do
                if [ "$pkg" = "obs-studio-stable" ]; then
                    append_unique_package SELECTED_OPTIONAL_PACKAGES luajit
                    break
                fi
            done

            return 0
        fi

        echo "Please try again with valid choices."
    done
}

# Function to handle optional package installation
install_optional_packages() {
    if [ ${#SELECTED_OPTIONAL_PACKAGES[@]} -eq 0 ]; then
        step_skip "no optional packages selected"
        return 0
    fi

    if ! packages_install "optional packages" "${SELECTED_OPTIONAL_PACKAGES[@]}"; then
        step_fail "some optional packages did not install"
    fi
}

# Deploy configuration files from repo/.config to ~/.config
deploy_configs() {
    echo "Deploying configuration files..."
    
    # Build a v5-only payload: the repository also retains an isolated v4
    # session, whose Hyprlang/JSON files must not replace the v5 Lua profile.
    local staged_config
    staged_config=$(mktemp -d) || return 1
    if ! bash "$REPO_DIR/lib/stage-v5-config.sh" "$REPO_DIR/.config" "$staged_config"; then
        rm -rf -- "$staged_config"
        echo "FATAL ERROR: Unable to stage v5 configuration." >&2
        return 1
    fi
    CONFIG_SOURCE_ROOT="$staged_config"

    if ! sudo -u "$ACTUAL_USER" mkdir -p "$CONFIG_DIR"; then
        rm -rf -- "$staged_config"
        return 1
    fi

    # Check every backup destination before moving any existing config.
    BACKUP_TIMESTAMP="$(date +%Y%m%d-%H%M%S-%N).$RANDOM"
    local item name target backup
    for item in "$CONFIG_SOURCE_ROOT"/*; do
        name=$(basename "$item")
        backup="$CONFIG_DIR/$name.bak.$BACKUP_TIMESTAMP"
        if [ -e "$backup" ] || [ -L "$backup" ]; then
            echo "Backup destination already exists: $backup" >&2
            rm -rf -- "$staged_config"
            return 1
        fi
    done
    echo "Backing up existing configuration files..."
    for item in "$CONFIG_SOURCE_ROOT"/*; do
        name=$(basename "$item")
        target="$CONFIG_DIR/$name"
        backup="$CONFIG_DIR/$name.bak.$BACKUP_TIMESTAMP"
        if [ -e "$target" ] || [ -L "$target" ]; then
            echo "  -> Backing up: $name to $(basename "$backup")"
            if ! mv -- "$target" "$backup"; then
                echo "Backup failed; previously moved backups are retained under $CONFIG_DIR." >&2
                rm -rf -- "$staged_config"
                return 1
            fi
        fi
    done
    # Do not copy over paths recreated during backup.
    for item in "$CONFIG_SOURCE_ROOT"/*; do
        target="$CONFIG_DIR/$(basename "$item")"
        if [ -e "$target" ] || [ -L "$target" ]; then
            echo "Destination appeared during deployment: $target; backups retained." >&2
            rm -rf -- "$staged_config"
            return 1
        fi
    done

    # Copy all configuration files from repo/.config to ~/.config
    echo "Copying configuration files from $CONFIG_SOURCE_ROOT to $CONFIG_DIR..."
    cp -Rf "$CONFIG_SOURCE_ROOT"/* "$CONFIG_DIR"/
    local copy_status=$?
    rm -rf -- "$staged_config"

    if [ "$copy_status" -eq 0 ]; then
        echo "Configuration files copied successfully!"
        
        # Fix ownership since we're running as root
        for name in fastfetch fish hypr kitty noctalia starship.toml; do
            chown -R "$ACTUAL_USER:$ACTUAL_USER" "$CONFIG_DIR/$name" || return 1
        done

        # If ddcutil was enabled, make sure the shell uses DDC monitor control.
        if [ "$DDCUTIL_ENABLED" -eq 1 ]; then
            if enable_noctalia_ddc "$CONFIG_DIR/noctalia/config.toml"; then
                echo "Enabled DDC support in noctalia/config.toml."
            fi
        fi
    else
        echo "ERROR: Failed to copy configuration files." >&2
        return 1
    fi
}



update_hypr_startup_config() {
    local startup_file="$ACTUAL_USER_HOME/.config/hypr/startup.lua"

    if [ ! -f "$startup_file" ]; then
        echo "Warning: Hyprland startup file '$startup_file' not found."
        return 0
    fi

    if [ "$INSTALL_NVIDIA_OPTIONAL" -eq 1 ]; then
        if grep -qF 'local enable_nvidia_optional = false' "$startup_file"; then
            echo "Enabling Nvidia-specific Hyprland options in $startup_file..."
            sed -i 's|^local enable_nvidia_optional = false$|local enable_nvidia_optional = true|' "$startup_file"
        else
            echo "Warning: Expected Nvidia toggle line not found in '$startup_file'."
        fi
    fi
}

# Set executable permissions for scripts
set_permissions() {
    SCRIPTS_PATH="$ACTUAL_USER_HOME/.config/hypr/Scripts"
    
    if [ -d "$SCRIPTS_PATH" ]; then
        echo "Setting execution permissions for scripts..."
        find "$SCRIPTS_PATH" -type f -exec chmod +x {} \;
    else
        echo "Warning: Hyprland scripts directory '$SCRIPTS_PATH' not found."
    fi
}

# Browser selection prompt
prompt_browser_installation() {
    if plan_answers; then
        case "$PLAN_BROWSER" in
            skip) BROWSER_CHOICE=6 ;;
            vivaldi) BROWSER_CHOICE=1 ;;
            brave) BROWSER_CHOICE=2 ;;
            zen) BROWSER_CHOICE=3 ;;
            firefox) BROWSER_CHOICE=4 ;;
            librewolf) BROWSER_CHOICE=5 ;;
        esac
        echo -e "\n--- Browser Installation ---"
        echo "The plan asks for $PLAN_BROWSER."
        return 0
    fi
    echo -e "\n--- Browser Installation ---"
    echo "Which browser would you like to install?"
    echo "  1. Vivaldi"
    echo "  2. Brave"
    echo "  3. Zen Browser"
    echo "  4. Firefox"
    echo "  5. LibreWolf"
    echo "  6. Skip browser installation"
    echo ""
    
    while true; do
        browser_choice=$(read_answer "Enter your choice (1-6): " 6)
        case "$browser_choice" in
            1)
                BROWSER_CHOICE=1
                break
                ;;
            2)
                BROWSER_CHOICE=2
                break
                ;;
            3)
                BROWSER_CHOICE=3
                break
                ;;
            4)
                BROWSER_CHOICE=4
                break
                ;;
            5)
                BROWSER_CHOICE=5
                break
                ;;
            6)
                BROWSER_CHOICE=6
                break
                ;;
            *)
                echo "Invalid choice. Please enter a number between 1 and 6."
                ;;
        esac
    done
}

# Browser installation
install_browser() {
    local package=''
    case "$BROWSER_CHOICE" in
        1) package='vivaldi' ;;
        2) package='brave-bin' ;;
        3) package='zen-browser-bin' ;;
        4) package='firefox' ;;
        5) package='librewolf' ;;
        *)
            step_skip "no browser selected"
            return 0
            ;;
    esac
    # Five branches that each said "Installing X..." and then installed X are one
    # question: which package. Naming it once means the plan, --needed and the
    # verdict are the same whichever browser a person picked.
    if ! packages_install "browser ($package)" "$package"; then
        step_fail "$package did not install"
    fi
}

# Setup ddcutil for monitor brightness control
setup_ddcutil() {
    echo -e "\n--- Optional: ddcutil Setup ---"
    echo "ddcutil allows you to control monitor brightness via DDC/CI protocol."
    local ddcutil_response

    if [ "$DEFAULT_INSTALL" -eq 1 ]; then
        ddcutil_response="y"
        echo "Default selection: configuring ddcutil."
    else
        ddcutil_response=$(read_answer "Do you want to install and configure ddcutil? (y/N): " n)
    fi
    
    if [[ "$ddcutil_response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
        # Install ddcutil
        if ! packages_install "ddcutil" ddcutil; then
            step_fail "ddcutil did not install"
            return 1
        fi

        # Install ddcutil-service (AUR, D-Bus activated)
        if command -v yay >/dev/null 2>&1; then
            if ! packages_aur_install "ddcutil-service (AUR)" "$ACTUAL_USER" ddcutil-service; then
                step_note "warning: ddcutil-service did not build; brightness still works without the D-Bus service"
            fi
        else
            step_note "warning: yay was not found; skipping ddcutil-service"
        fi
        
        # Load i2c-dev module
        modprobe i2c-dev
        if [ $? -ne 0 ]; then
            echo "Warning: Failed to load i2c-dev module."
        fi
        
        # Make i2c-dev load on boot
        if ! echo "i2c-dev" > /etc/modules-load.d/i2c-dev.conf; then
            echo "Warning: Failed to configure i2c-dev autoload."
        fi

        # Reload udev rules so ddcutil permissions are applied immediately
        udevadm control --reload-rules
        udevadm trigger
        
        # List i2c devices
        echo "Available i2c devices:"
        ls /dev/i2c-* 2>/dev/null || echo "No i2c devices found (this is normal if not yet configured)"
        
        # Add user to i2c group
        usermod -aG i2c "$ACTUAL_USER"
        if [ $? -ne 0 ]; then
            echo "Warning: Failed to add user to i2c group."
        fi

        # Quick runtime validation; service is D-Bus activated and should respond.
        if ! sudo -u "$ACTUAL_USER" ddcutil-client detect >/dev/null 2>&1; then
            echo "Warning: ddcutil D-Bus detect failed right now. This can still work after relogin/reboot."
        fi

        DDCUTIL_ENABLED=1
        
        step_note "log out and back in for the i2c group to take effect"
    else
        step_skip "ddcutil not selected"
    fi
}

# Set default file manager to Thunar
set_default_file_manager() {
    echo ""
    echo "Setting Thunar as default file manager..."
    # Ensure the user config directory exists so xdg-mime writes to the correct path.
    sudo -u "$ACTUAL_USER" mkdir -p "$ACTUAL_USER_HOME/.config"
    sudo -u "$ACTUAL_USER" xdg-mime default thunar.desktop inode/directory application/x-gnome-saved-search
    echo "Default file manager set to Thunar."
}

# Create GTK bookmarks for Thunar
create_thunar_bookmarks() {
    echo ""
    echo "Creating Thunar bookmarks..."

    local gtk_dir="$ACTUAL_USER_HOME/.config/gtk-3.0"
    local bookmarks_file="$gtk_dir/bookmarks"

    sudo -u "$ACTUAL_USER" mkdir -p "$gtk_dir"

    sudo -u "$ACTUAL_USER" tee "$bookmarks_file" >/dev/null <<EOF
file://$ACTUAL_USER_HOME/Documents
file://$ACTUAL_USER_HOME/Downloads
file://$ACTUAL_USER_HOME/Pictures
file://$ACTUAL_USER_HOME/Music
file://$ACTUAL_USER_HOME/Videos
file://$ACTUAL_USER_HOME/.config/hypr
EOF

    echo "Thunar bookmarks created at $bookmarks_file."
}

# Copy backup config files if available
copy_backup_configs() {
    echo -e "\n--- Optional: Copy Backup Configs ---"
    
    local config_source="$REPO_DIR/backup/.config"
    
    if [[ ! -d "$config_source" ]]; then
        echo "No backup folder found at $REPO_DIR/backup/.config"
        echo "Skipping backup config restoration."
        return 0
    fi
    
    echo "Found backup configs at: $config_source"
    backup_response=$(read_answer "Do you want to restore config files from backup? (y/N): " n)
    
    if [[ "$backup_response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
        echo "Copying config files from backup to $CONFIG_DIR..."
        cp -Rf "$config_source"/* "$CONFIG_DIR"/
        
        if [ $? -eq 0 ]; then
            echo "Config files copied successfully!"
            
            # Ownership follows the paths this step copied, and nothing else. It
            # used to be `chown -R "$CONFIG_DIR"`, which is a claim about every
            # file in every configuration directory the user owns: the ones this
            # installer has never heard of, the ones another program is writing
            # right now, and anything a running session created between the copy
            # and this line. The only paths this step can make a claim about are
            # the ones it just wrote. INS-02.
            local restored restored_name
            for restored in "$config_source"/*; do
                [ -e "$restored" ] || continue
                restored_name=$(basename -- "$restored")
                if [ -e "$CONFIG_DIR/$restored_name" ] || [ -L "$CONFIG_DIR/$restored_name" ]; then
                    chown -R "$ACTUAL_USER:$ACTUAL_USER" "$CONFIG_DIR/$restored_name" \
                        || echo "Warning: could not set ownership of $CONFIG_DIR/$restored_name." >&2
                fi
            done

            # Keep DDC support enabled if ddcutil setup was selected: a restored
            # backup carries whatever the file said before this run reached it.
            if [ "$DDCUTIL_ENABLED" -eq 1 ]; then
                if enable_noctalia_ddc "$CONFIG_DIR/noctalia/config.toml"; then
                    echo "Re-enabled DDC support in noctalia/config.toml after the restore."
                fi
            fi
            
            # If running under Hyprland, reload it to apply config changes
            if [[ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]]; then
                echo "Detected Hyprland environment. Reloading Hyprland to apply new configs..."
                hyprctl reload 2>/dev/null || echo "Note: Could not reload Hyprland. You may need to restart it manually."
                sleep 2
            fi
        else
            echo "ERROR: Failed to copy backup config files."
        fi
    else
        echo "Skipping backup config restoration."
    fi
}

# Apply optional Dolby PipeWire profile
apply_dolby_pipewire_profile() {
    if [ "$AUDIO_MODE" != "dolby" ]; then
        return 0
    fi

    local pipewire_source="$REPO_DIR/pipewire"
    local pipewire_target="$CONFIG_DIR/pipewire"

    echo -e "\n--- Applying Dolby PipeWire Profile ---"

    if [ ! -d "$pipewire_source" ]; then
        echo "Warning: Dolby profile selected, but no '$pipewire_source' folder was found."
        return 0
    fi

    echo "Copying Dolby PipeWire config to $pipewire_target..."
    sudo -u "$ACTUAL_USER" mkdir -p "$pipewire_target"
    cp -Rf "$pipewire_source"/* "$pipewire_target"/

    if [ $? -eq 0 ]; then
        chown -R "$ACTUAL_USER:$ACTUAL_USER" "$pipewire_target"
        echo "Dolby PipeWire profile applied successfully."
    else
        echo "Warning: Failed to apply Dolby PipeWire profile."
    fi
}

setup_noctalia_greeter() {
    echo -e "\n--- Noctalia Greeter Setup ---"

    local greetd_config_file="/etc/greetd/config.toml"
    local greeter_user="greeter"
    local session_bin="/usr/bin/noctalia-greeter-session"

    if command -v noctalia-greeter-session >/dev/null 2>&1; then
        session_bin=$(command -v noctalia-greeter-session)
    fi

    if ! id -u "$greeter_user" >/dev/null 2>&1; then
        echo "Creating greeter user '$greeter_user'..."
        useradd -r -s /usr/bin/nologin -d /var/lib/noctalia-greeter "$greeter_user"
    fi

    echo "Preparing greeter state directory..."
    mkdir -p /var/lib/noctalia-greeter
    # 0750 rather than the umask default of 0755. The greeter's own setup tightens
    # this directory to the greeter account (kSyncedDirMode = S_IRWXU | S_IRGRP |
    # S_IXGRP, noctalia-greeter src/greeter/greeter_preferences.cpp:29, applied at
    # :481). It holds sync.toml, greeter.toml and the synced wallpaper images: no
    # secret, but not a directory every local user should be able to list either.
    chmod 0750 /var/lib/noctalia-greeter
    chown -R "$greeter_user:$greeter_user" /var/lib/noctalia-greeter

    if [ -f "$greetd_config_file" ]; then
        cp -a "$greetd_config_file" "$greetd_config_file.bak.$(date +%s)"
    fi

    echo "Writing greetd configuration to $greetd_config_file..."
    mkdir -p /etc/greetd
    cat > "$greetd_config_file" <<EOF
[terminal]
vt = 1

[default_session]
command = "$session_bin"
user = "$greeter_user"
EOF

    if [ -x /usr/share/noctalia-greeter/setup_greetd_pam.sh ]; then
        echo "Configuring greetd PAM integration for Noctalia Greeter..."
        if ! bash /usr/share/noctalia-greeter/setup_greetd_pam.sh; then
            echo "Warning: greetd PAM setup failed."
        fi
    else
        echo "Warning: /usr/share/noctalia-greeter/setup_greetd_pam.sh was not found."
    fi
}

# --- The steps this repository's own artifacts need ---
#
# Everything above installs packages and other people's configuration. The steps
# below install *this repository*: the commands the session calls by bare name,
# the menu entry that launches the settings window, the PATH that makes both
# resolve, and the wallpapers the picker reads. Without them an install finishes
# "successfully" and the session's own shortcuts do nothing, which is what
# docs/UNVERIFIED.md records as KB-01 and SET-10.

#: Where the installer writes down every path it created outside the repository.
#: A person can read it, a future uninstall can be exact about it, and a second
#: run can tell what it already owns.
install_manifest_path() {
    printf '%s\n' "$ACTUAL_USER_HOME/.local/state/iarch/install-manifest.txt"
}

#: The manifest, read back. A failed run's report is the one place a person needs the
#: answer to "what did it touch" *now*, and the manifest is the only record of it: the
#: step that deploys configuration exits before the end of the main flow, so nothing
#: downstream of it ever prints a summary. Printing the manifest's *path* -- which is
#: what this report used to do -- answers a different question ("where would the list
#: be?") than the one being asked.
manifest_lines() {
    local manifest
    manifest="$(install_manifest_path)"
    [ -f "$manifest" ] || return 0
    # `grep -c .` counts a line of spaces as a line; a manifest written by
    # record_installed_file has one path per line and never a blank one, so a blank
    # one is damage and must not be counted as a file.
    grep -c '[^[:space:]]' -- "$manifest" 2>/dev/null || true
}

failed_run_report() {
    local manifest count lines created_in_this_run backup
    local -a backups
    manifest="$(install_manifest_path)"
    lines="$(manifest_lines)"
    created_in_this_run=${lines:-0}
    backups=()
    if [ -n "${BACKUP_TIMESTAMP:-}" ] && [ -d "${CONFIG_DIR:-}" ]; then
        for backup in "$CONFIG_DIR"/*.bak."$BACKUP_TIMESTAMP"; do
            [ -e "$backup" ] || [ -L "$backup" ] || continue
            backups+=("$backup")
        done
    fi
    printf '\n  What this run touched, and where what it replaced went:\n' >&2
    if [ "$created_in_this_run" -gt 0 ]; then
        printf '    files it created   %d, listed one per line in %s\n' \
            "$created_in_this_run" "$manifest" >&2
    else
        printf '    files it created   none recorded in %s\n' "$manifest" >&2
    fi
    count=${#backups[@]}
    if [ "$count" -gt 0 ]; then
        printf '    backups it made    %d, named below\n' "$count" >&2
        printf '                       %s\n' "${backups[@]}" >&2
    elif [ -n "${BACKUP_TIMESTAMP:-}" ]; then
        printf '    backups it made    none: nothing existed to move aside\n' >&2
    else
        printf '    backups it made    none: the run stopped before configuration was deployed\n' >&2
    fi
    # pacman.conf's backup is named with an epoch rather than the run's timestamp, so it
    # is found through the variable the step wrote rather than by a pattern guessed here.
    if [ -n "${PACMAN_CONF_BACKUP:-}" ] && [ -e "${PACMAN_CONF_BACKUP}" ]; then
        printf '    pacman.conf        %s\n' "$PACMAN_CONF_BACKUP" >&2
    fi
}

record_installed_file() {
    local path=$1 manifest
    manifest="$(install_manifest_path)"
    if ! sudo -u "$ACTUAL_USER" mkdir -p -- "$(dirname -- "$manifest")"; then
        step_note "warning: could not create $(dirname -- "$manifest"); the manifest is not being kept"
        return 1
    fi
    if [ -f "$manifest" ] && grep -Fxq -- "$path" "$manifest"; then
        return 0
    fi
    printf '%s\n' "$path" | sudo -u "$ACTUAL_USER" tee -a -- "$manifest" >/dev/null
}

#: Step one, and the only step that changes nothing on the machine it reports on.
#: The report is written where a person can read it after the run, recorded in the
#: manifest, and its blockers decide whether the run happens at all. A blocker is a
#: fact that makes every later step certain to fail -- this is not vanilla Arch
#: Linux, another transaction holds the pacman lock, or there is no pacman to plan
#: against -- and everything else is a warning that gets printed and carried on
#: past, because a judgement this script has no evidence for is not a reason to
#: stop somebody's install. The outbound probe is a warning for exactly that
#: reason: it reaches GitHub, while the next step fetches from
#: keyserver.ubuntu.com and cdn-mirror.chaotic.cx, and a machine behind an
#: allowlist can fail one and serve the other.
preflight_report() {
    local tool="$REPO_DIR/tools/preflight.py" path findings line
    if ! command -v python3 >/dev/null 2>&1; then
        step_fail "python3 is not installed, and both the report and the DDC step need it"
        return 1
    fi
    if [ ! -f "$tool" ]; then
        step_fail "tools/preflight.py is missing; this checkout is incomplete"
        return 1
    fi
    if ! path="$(preflight_collect)"; then
        step_fail "the read-only report did not run"
        return 1
    fi
    record_installed_file "$path" || true
    step_note "the report is at $path"
    local family=''
    if family="$(preflight_family)"; then
        case "$family" in
            blackarch) step_note "this machine is BlackArch: supported, as the Arch path with extra repositories" ;;
            arch)      ;;
            fedora)    step_note "this is Fedora; install.sh is the Arch path" ;;
            *)         step_note "unrecognised distribution family: $family" ;;
        esac
    fi
    # The table comes first: six rows, one per thing that can stop an install, so the
    # answer to "can this machine take it" is readable without the prose below it.
    preflight_status_table
    # A derivative is a warning with a question, not a blocker, once --allow-derivative
    # (or the plan) says so -- and the same finding is printed either way.
    #
    # `preflight_gate` below is what decides whether this run continues, from the same
    # report through its own reader. A failure *here* is a printer that could not run, so
    # it is said out loud rather than left to the gate to find again: the two used to
    # disagree about which of them owned the verdict, and the exit status of this line
    # was read by nobody.
    if ! findings="$(python3 "$tool" --blockers --from-report "$path" --allow-derivative)"; then
        step_note "warning: the findings for this report could not be printed"
    fi
    while IFS= read -r line; do
        case "$line" in
            'BLOCKER: '*) step_note "$line" ;;
            'WARN: '*)    step_note "warning: ${line#WARN: }" ;;
            '')           ;;
            *)            step_note "$line" ;;
        esac
    done <<< "$findings"
    # --allow-derivative turns the derivative finding into a warning for the exit code
    # only. Whether this run may continue is decided below, by the one question that
    # finding asks, so a derivative is never silently accepted and never silently
    # refused.
    if ! preflight_gate; then
        echo "This machine cannot take this install, and nothing has been changed. Re-run ./install.sh --preflight-only for the read-only report." >&2
        step_fail "these checks stopped the run, and the lines above say why nothing was changed"
        return 1
    fi
    # Last, and only after the machine is allowed: where the answers come from. A run
    # with a plan or a file has already answered; otherwise the wizard opens here, on
    # this terminal, before the first package is touched.
    choose_how_to_answer
}

install_core_packages() {
    # This step used to print a countdown and then hand pacman every name in
    # PACKAGES whether the machine had it or not. The plan the library prints is
    # more useful than a countdown: it says how many of the eighty-seven are
    # already current, and a machine that is current opens no transaction.
    if ! packages_install "core packages" "${PACKAGES[@]}"; then
        step_fail "the core packages did not install"
        return 1
    fi
}

upgrade_system() {
    # A partial upgrade is not a state this session can be tested in, and the
    # AUR builds later in the run compile against whatever is installed now.
    #
    # The upgrade is announced before it happens, which is the half of INS-01
    # this step owns: the library already reads the local database, so the size
    # of a whole-system transaction is knowable before it starts, and a person
    # who cannot see that a step will replace four hundred packages has not
    # consented to it. The --noconfirm stays, because pacman would otherwise ask
    # a second time in the middle of a step that has just said what it is doing,
    # and the review above is the answer to the question that flag skips.
    local outdated count
    packages_refresh_sync_db || true
    outdated="$(packages_outdated_names)" || outdated=''
    if [ -n "$outdated" ]; then
        count=$(printf '%s\n' "$outdated" | grep -c . || true)
        step_note "the system upgrade will change $count package(s)"
        printf '%s\n' "$outdated" | head -20 | sed 's/^/     /' >&2
        if [ "$count" -gt 20 ]; then
            step_note "and $((count - 20)) more; pacman lists the rest itself"
        fi
    else
        step_note "nothing in the local database is out of date, so the upgrade changes nothing"
    fi
    if ! pacman -Syu --noconfirm; then
        step_fail "the system upgrade did not complete"
        return 1
    fi
    # The upgrade just changed the answer every later plan is computed from.
    packages_invalidate_cache
}

update_user_directories() {
    # Runs before the wallpaper step on purpose: this is what writes
    # ~/.config/user-dirs.dirs, which is where that step reads the Pictures
    # directory from.
    if ! sudo -u "$ACTUAL_USER" xdg-user-dirs-update; then
        step_note "warning: user directories were not updated"
    fi
}

configure_file_manager() {
    set_default_file_manager
    create_thunar_bookmarks
}

install_icon_themes() {
    local targets=()
    if ! command -v yay >/dev/null 2>&1; then
        step_fail "yay is not installed, so the icon themes cannot be fetched"
        return 1
    fi
    if pacman -Qq bibata-cursor-theme >/dev/null 2>&1 ||
       pacman -Qq "$CURSOR_PACKAGE" >/dev/null 2>&1; then
        step_note "a Bibata cursor theme is already installed; leaving it alone"
    else
        targets+=("$CURSOR_PACKAGE")
    fi
    targets+=("${ICON_PACKAGES[@]}")
    # Deliberately not fatal: the session falls back to another theme, and an
    # install that stops here would leave a machine with no configuration at all.
    if ! packages_aur_install "icons and cursors" "$ACTUAL_USER" "${targets[@]}"; then
        step_note "warning: some icon or cursor themes did not install"
    fi
    if ! packages_aur_install "folder icons" "$ACTUAL_USER" "$FOLDER_ICONS_PACKAGE"; then
        step_note "warning: $FOLDER_ICONS_PACKAGE did not install; folder icons keep their default colour"
    fi
}

render_session_theme() {
    local renderer="$REPO_DIR/tools/render_theme.py"
    if [ ! -f "$renderer" ]; then
        step_fail "tools/render_theme.py is missing from this checkout"
        return 1
    fi
    if ! sudo -u "$ACTUAL_USER" env \
            HOME="$ACTUAL_USER_HOME" \
            XDG_CONFIG_HOME="$ACTUAL_USER_HOME/.config" \
            IARCH_CONFIG_DIR="$ACTUAL_USER_HOME/.config/iarch" \
            python3 "$renderer"; then
        step_fail "the saved session theme could not be rendered"
        return 1
    fi
    # The renderer may create these paths on the first install. Record only
    # paths that now exist; record_installed_file de-duplicates the manifest.
    local relative path
    for relative in \
        ".config/hypr/generated/theme.lua" \
        ".config/noctalia/palettes/iarch-active.json" \
        ".config/kitty/theme.conf" \
        ".config/iarch/sounds/active-notify.ogg" \
        ".config/iarch/sounds/active-urgent.ogg" \
        ".local/share/sounds/iarch-session/index.theme" \
        ".local/share/sounds/iarch-session/stereo/message-new-instant.ogg"; do
        path="$ACTUAL_USER_HOME/$relative"
        if [ -e "$path" ] || [ -L "$path" ]; then
            record_installed_file "$path" || return 1
        fi
    done
    step_note "rendered the saved theme without changing ~/.config/iarch/theme.json"
}

install_repo_commands() {
    # The session's keybinds call iarch-keybinds and iarch-cheatsheet by bare
    # name, the menu entry below launches iarch-settings the same way, and none
    # of those names exist on a fresh machine. The linker writes one small
    # wrapper per command into ~/.local/bin, tags each with a marker line so it
    # can tell its own files from anything else, and refuses to overwrite a file
    # it did not write.
    local linker="$REPO_DIR/scripts/iarch-link-cli.sh"
    if [ ! -f "$linker" ]; then
        step_fail "scripts/iarch-link-cli.sh is missing from this checkout"
        return 1
    fi
    if ! sudo -u "$ACTUAL_USER" bash "$linker" --force; then
        step_fail "the session commands could not be linked onto PATH"
        return 1
    fi
    record_installed_file "$ACTUAL_USER_HOME/.local/state/iarch/install-manifest.txt"
    step_note "wrappers written into $ACTUAL_USER_HOME/.local/bin"
}

install_session_path() {
    # ~/.local/bin is not on the PATH of a compositor a display manager started:
    # nothing reads a shell profile on that path. environment.d is the mechanism
    # systemd documents for a user session's environment, so one marked file goes
    # there. Whether the greeter this installer sets up hands that environment to
    # Hyprland is not something a sandbox can watch, and it is recorded as
    # INS-07 in docs/UNVERIFIED.md rather than assumed here.
    local dir="$ACTUAL_USER_HOME/.config/environment.d"
    local target="$dir/iarch-cli-path.conf"
    if ! sudo -u "$ACTUAL_USER" mkdir -p -- "$dir"; then
        step_fail "could not create $dir"
        return 1
    fi
    # A heredoc cannot be the condition of an `if !` -- bash rejects the
    # compound command -- so the two lines are printed into the pipe instead.
    # Both stay single-quoted here and are written literally, because
    # environment.d expands $HOME and $PATH when the session reads the file.
    if ! printf '# Managed by %s install.sh\nPATH=$HOME/.local/bin:$PATH\n' \
            "$IARCH_PRODUCT_NAME" |
        sudo -u "$ACTUAL_USER" tee -- "$target" >/dev/null; then
        step_fail "could not write $target"
        return 1
    fi
    record_installed_file "$target"
    step_note "$target adds ~/.local/bin to the session PATH"
}

install_menu_entry() {
    # The desktop entry is written against the specification and has always been
    # correct; what never happened is anybody copying it where a menu reads it,
    # or installing an icon under the name its Icon= key gives. SET-10 in
    # docs/UNVERIFIED.md records both halves of that.
    local app_id='dev.safari.iarch.settings'
    local entry="$REPO_DIR/iarch/settings-app/$app_id.desktop"
    local logo="$REPO_DIR/assets/branding/iarch-logo.svg"
    local apps="$ACTUAL_USER_HOME/.local/share/applications"
    local icons="$ACTUAL_USER_HOME/.local/share/icons/hicolor/scalable/apps"
    if [ ! -f "$entry" ]; then
        step_fail "the desktop entry is missing from this checkout"
        return 1
    fi
    if ! sudo -u "$ACTUAL_USER" mkdir -p -- "$apps" "$icons"; then
        step_fail "could not create the menu directories"
        return 1
    fi
    if ! cp -- "$entry" "$apps/$app_id.desktop" || ! cp -- "$logo" "$icons/$app_id.svg"; then
        step_fail "could not copy the menu entry or its icon"
        return 1
    fi
    chown "$ACTUAL_USER:$ACTUAL_USER" "$apps/$app_id.desktop" "$icons/$app_id.svg" || return 1
    record_installed_file "$apps/$app_id.desktop"
    record_installed_file "$icons/$app_id.svg"
    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database "$apps" >/dev/null 2>&1 ||
            step_note "warning: update-desktop-database did not refresh $apps"
    fi
    step_note "$apps/$app_id.desktop (Exec=iarch-settings, Icon=$app_id)"
}

#: The directory the shell's wallpaper picker reads, resolved the way noctalia
#: v5.4.1 resolves it: XDG_PICTURES_DIR from ~/.config/user-dirs.dirs, else
#: $HOME/Pictures (src/util/file_utils.h:117-230; see docs/WALLPAPERS.md). The
#: session's own environment variable is not readable from a root shell, and
#: user-dirs.dirs is the file it is set from, so this reads the file.
pictures_directory() {
    local dirs="$ACTUAL_USER_HOME/.config/user-dirs.dirs" line value
    if [ -f "$dirs" ]; then
        line=$(grep -m1 '^XDG_PICTURES_DIR=' -- "$dirs" || true)
        value=${line#XDG_PICTURES_DIR=}
        value=${value%\"}
        value=${value#\"}
        value=${value/\$HOME/"$ACTUAL_USER_HOME"}
        if [ -n "$value" ]; then
            printf '%s\n' "$value"
            return 0
        fi
    fi
    printf '%s\n' "$ACTUAL_USER_HOME/Pictures"
}

deploy_wallpapers() {
    # The art is committed under assets/wallpapers and has never been copied
    # anywhere a picker looks, so a fresh install offered nothing this repository
    # shipped. It goes into a named folder rather than loose into Pictures, and
    # an identical file is left alone so a second run copies nothing.
    local pictures target source name count=0 skipped=0
    pictures="$(pictures_directory)"
    target="$pictures/Wallpapers/$IARCH_PRODUCT_NAME"
    if ! sudo -u "$ACTUAL_USER" mkdir -p -- "$target"; then
        step_fail "could not create $target"
        return 1
    fi
    for source in "$REPO_DIR"/assets/wallpapers/*.webp \
                  "$REPO_DIR"/assets/wallpapers/generated/*.webp \
                  "$REPO_DIR"/assets/wallpapers/desktop/*.webp; do
        [ -e "$source" ] || continue
        name=$(basename -- "$source")
        if [ -f "$target/$name" ] && cmp -s -- "$source" "$target/$name"; then
            skipped=$((skipped + 1))
            continue
        fi
        if ! cp -- "$source" "$target/$name"; then
            step_fail "could not copy $name into $target"
            return 1
        fi
        chown "$ACTUAL_USER:$ACTUAL_USER" "$target/$name" || return 1
        record_installed_file "$target/$name"
        count=$((count + 1))
    done
    if [ "$count" -eq 0 ] && [ "$skipped" -eq 0 ]; then
        step_skip "no wallpapers are committed under assets/wallpapers"
        return 0
    fi
    step_note "$count copied, $skipped already there: $target"
    step_note "point Noctalia Settings at that folder, or pick from it directly"
}

#: Where the installer writes down which display manager was enabled before it
#: switched this machine to greetd. A change to what boots the machine is the one
#: change in this run a person may want undone without reinstalling what they had,
#: and it is not recoverable from the configuration files: `systemctl disable`
#: leaves no record of what it replaced. INS-03.
display_manager_state_path() {
    printf '%s\n' "$ACTUAL_USER_HOME/.local/state/iarch/display-manager-before.txt"
}

# Written once, before the first switch, so a second run does not overwrite the
# answer with "greetd". A machine with no display manager enabled gets the word
# `none`, because an empty file cannot be told from a file nobody wrote.
record_display_manager_state() {
    local state dir unit found=''
    state="$(display_manager_state_path)"
    if [ -f "$state" ]; then
        step_note "the display manager this machine had is already recorded in $state"
        return 0
    fi
    for unit in sddm gdm lightdm lxdm ly greetd; do
        if systemctl is-enabled "$unit" >/dev/null 2>&1; then
            found="$found$unit "
        fi
    done
    dir="$(dirname -- "$state")"
    if ! mkdir -p -- "$dir" 2>/dev/null; then
        step_note "warning: could not create $dir, so the previous display manager is not recorded"
        return 1
    fi
    if [ -n "$found" ]; then
        printf '%s\n' $found > "$state"
    else
        printf 'none\n' > "$state"
    fi
    chown "$ACTUAL_USER:$ACTUAL_USER" -- "$state" 2>/dev/null || true
    record_installed_file "$state" || true
    step_note "before this step the machine booted: $(tr '\n' ' ' < "$state")"
    return 0
}

install_greeter() {
    # The greeter is an AUR package, so it needs yay; a machine without yay has
    # no login manager and there is nothing to log into, which makes this fatal.
    if ! command -v yay >/dev/null 2>&1; then
        step_fail "yay is not installed and the greeter only exists in the AUR"
        return 1
    fi
    if ! packages_aur_install "login manager (AUR)" "$ACTUAL_USER" noctalia-greeter-git; then
        step_fail "noctalia-greeter-git did not build"
        return 1
    fi
    if ! setup_noctalia_greeter; then
        step_fail "greetd could not be configured for the greeter"
        return 1
    fi
    record_display_manager_state || true
    step_note "disabling sddm, enabling greetd"
    systemctl disable sddm >/dev/null 2>&1 || step_note "sddm was not enabled"
    if ! systemctl enable greetd; then
        step_fail "greetd could not be enabled"
        return 1
    fi
}

# run_step TITLE COMMAND... announces one step, runs it, and prints the verdict
# the command asked for. A command that only exits non-zero gets a generic
# failure, so a step can never finish without saying how it went.
run_step() {
    local title=$1
    shift
    step_begin "$title"
    if ! "$@" && [ "$STEP_VERDICT" = 'ok' ]; then
        step_fail "$title returned a failure"
    fi
    finish_step
}

# fatal_step is run_step for a step whose failure stops the install. Without the
# repository, the core packages, the configuration payload or the login manager
# there is no session to log into, and continuing would leave a half-installed
# machine that is harder to diagnose than a stopped one. The report that runs
# before all of them is fatal for the same reason from the other end: on a
# machine that is not Arch, or one whose package database is locked by a
# transaction still running, every step after it fails and the summary lists
# twenty-four failures instead of one cause.
fatal_step() {
    local title=$1
    shift
    step_begin "$title"
    if ! "$@"; then
        if [ "$STEP_VERDICT" = 'ok' ]; then
            step_fail "$title returned a failure"
        fi
        finish_step
        echo ""
        echo "ERROR: $STEP_TITLE failed; stopping the installation." >&2
        wizard_summary
        # Keep the standard shell failure code for compatibility with callers;
        # machine-readable report status is provided by --doctor/--preflight-only.
        exit 1
    fi
    finish_step
}

prompt_reboot() {
    local answer
    if [ "$DEFAULT_INSTALL" -eq 1 ] || [ ! -t 0 ]; then
        printf '\nNot rebooting: no terminal to ask on. Reboot when ready and\n'
        printf 'choose %s on the login screen.\n' "$IARCH_PRODUCT_NAME"
        return 0
    fi
    while true; do
        printf '\n%sReboot now?%s [y/N] ' "$BOLD" "$ALL_OFF"
        read -r answer
        case "$answer" in
            y|Y|yes|YES)
                printf 'Rebooting...\n'
                reboot now
                return 0
                ;;
            n|N|no|NO|'')
                printf 'Not rebooting. Log out and back in, then choose %s on the login screen.\n' \
                    "$IARCH_PRODUCT_NAME"
                return 0
                ;;
            *)
                printf 'Please answer y or n.\n'
                ;;
        esac
    done
}

install_dynamic_shell() {
    if [ -n "${SESSION_MODE+x}" ] && [ "$SESSION_MODE" != dynamic ] && [ "$SESSION_MODE" != all ]; then
        step_skip "Dynamic session was not selected"
        return 0
    fi
    # Arch extra carries quickshell 0.3.2 (checked 2026-11-09). This optional
    # step never enables or starts the unfinished engine, and never replaces a
    # user-owned configuration. A package failure must not break Classic.
    if ! packages_install "experimental shell toolkit" quickshell python-jsonschema python-pillow; then
        step_fail "the experimental shell toolkit could not be installed; Classic remains available"
        return 1
    fi
    local target="$ACTUAL_USER_HOME/.config/quickshell/iarch"
    local existed=0
    if [ -e "$target" ] || [ -L "$target" ]; then existed=1; fi
    if ! sudo -u "$ACTUAL_USER" env HOME="$ACTUAL_USER_HOME" \
        XDG_CONFIG_HOME="$ACTUAL_USER_HOME/.config" python3 "$REPO_DIR/iarch/cli/shell_setup.py"; then
        step_fail "the experimental shell configuration was not linked; existing files were kept"
        return 1
    fi
    if [ "$existed" -eq 0 ]; then record_installed_file "$target" || return 1; fi
    step_note "experimental shell installed but not enabled or started"
}


# Install only files absent from the user's font directory. Existing files are
# never claimed in the uninstall manifest; failures do not enable the shell.
select_default_engine() {
    # Persist the requested login engine as the shell-switch record, with the existing
    # atomic backup/restore policy. Dynamic is enabled only after its payload step.
    local repo="$REPO_DIR" engine="$DEFAULT_ENGINE" home="$ACTUAL_USER_HOME" user="$ACTUAL_USER"
    sudo -u "$user" env HOME="$home" PYTHONPATH="$repo" python3 - "$repo" "$engine" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
from iarch.cli import engine_state
engine = sys.argv[2]
if engine == "dynamic":
    engine_state.set_dynamic_engine_enabled(True)
record = engine_state.engine_record()
engine_state.write_engine_record(engine, record.get("engine"))
print(f"default login engine recorded: {engine}")
PY
}

install_dynamic_fonts() {
    if [ -n "${SESSION_MODE+x}" ] && [ "$SESSION_MODE" != dynamic ] && [ "$SESSION_MODE" != all ]; then
        step_skip "Dynamic session was not selected"
        return 0
    fi
    local tool="$REPO_DIR/iarch/cli/shell_fonts_install.py" paths path
    if ! paths="$(sudo -u "$ACTUAL_USER" env HOME="$ACTUAL_USER_HOME" python3 "$tool")"; then
        step_skip "bundled fonts could not be installed; shell-local fonts remain available"
        return
    fi
    if [ -z "$paths" ]; then
        step_note "bundled shell fonts are already present"
        return
    fi
    while IFS= read -r path; do
        [ -n "$path" ] || continue
        if ! record_installed_file "$path"; then
            step_note "warning: could not record $path in the uninstall manifest"
        fi
    done <<< "$paths"
    if command -v fc-cache >/dev/null 2>&1; then
        if ! sudo -u "$ACTUAL_USER" env HOME="$ACTUAL_USER_HOME" fc-cache -f "$ACTUAL_USER_HOME/.local/share/fonts/iarch"; then
            step_note "warning: font cache refresh failed; retry fc-cache after installation"
        fi
    fi
}

deploy_dynamic_themes() {
    # The six Dynamic packs are ordinary files under data/themes/, addressed by an
    # absolute path from this checkout, so `iarch-theme` reads them where they lie and
    # there is nothing to copy -- and nothing to go stale when the checkout is pulled.
    # What a pack cannot do by existing is be checked on the machine it will run on,
    # so this step validates all six here, reads every sound as a WAV and confirms it
    # is 48 kHz/16-bit/mono, and prints what it found. It never enables the shell and
    # never applies a theme: choosing one is the person's, afterwards, in a session.
    local tool="$REPO_DIR/tools/iarch_check.py" rejected=0
    if [ ! -f "$tool" ]; then
        step_fail "tools/iarch_check.py is missing from this checkout"
        return 1
    fi
    if [ "$THEME_SELECTION" != all ]; then
        local selected_file
        selected_file="$(mktemp)" || { step_fail "could not stage the selected theme list"; return 1; }
        printf '%s\n' "$THEME_SELECTION" | tr ',' '\n' > "$selected_file"
        if ! python3 - "$REPO_DIR" "$selected_file" <<'PYTHON'
import sys
from pathlib import Path
root = Path(sys.argv[1])
selected = {line.strip() for line in Path(sys.argv[2]).read_text().splitlines() if line.strip()}
dynamic = {p.name for p in (root / "data/themes").iterdir()
           if p.is_dir() and (p / "theme.json").is_file()}
presets = {p.stem for p in (root / "data/design/presets").glob("*.json")}
unknown = sorted(selected - dynamic - presets)
if unknown:
    print("unknown theme IDs: " + ", ".join(unknown), file=sys.stderr)
    raise SystemExit(2)
if selected:
    print("selected theme IDs: " + ", ".join(sorted(selected)))
else:
    print("no optional themes selected")
PYTHON
        then
            rm -f -- "$selected_file"; step_fail "the selected theme list contains an unknown ID"; return 1
        fi
        rm -f -- "$selected_file"
    fi
    if ! sudo -u "$ACTUAL_USER" env HOME="$ACTUAL_USER_HOME" \
            python3 "$tool" --repo "$REPO_DIR" --quiet; then
        rejected=1
    fi
    if [ "$rejected" -eq 1 ]; then
        # A failed self-check here is a checkout that cannot run its own themes, which
        # is worth stopping a person before they log into it, but not worth aborting an
        # otherwise finished install: Classic still starts the machine.
        step_fail "the self-check reported a failure; run sudo ./install.sh, then: $REPO_DIR/scripts/iarch-check.sh"
        return 1
    fi
    step_note "six packs present and valid; sounds 48 kHz/16-bit/mono"
    step_note "choose one in a session with: iarch-theme list, then iarch-theme apply <id>"
}

skip_dynamic_themes() {
    step_skip "not selected in the requested session/theme scope"
}

install_legacy_session_payload() {
    sudo -u "$ACTUAL_USER" env HOME="$ACTUAL_USER_HOME" \\
        bash "$SCRIPT_DIR/lib/installer-modes/legacy-v4.sh" --yes
}

# --- Main Installation Flow ---
#
# One numbered pass, in the order the machine needs it: repositories before
# packages, packages before configuration, configuration before the things that
# launch it, and the login manager last because it is what makes the session
# reachable at all. Every step prints a verdict, and the summary at the end lists
# the ones that did not finish.

wizard_banner
if [ "$RESUME_MODE" -eq 1 ]; then echo "Resume requested: replaying the saved plan through idempotent managed steps."; fi
if [ "$REPAIR_MODE" -eq 1 ]; then echo "Repair requested: rechecking and restoring managed files."; fi
if [ "$UPDATE_MODE" -eq 1 ]; then echo "Update requested: applying this checkout's managed files."; fi

# The questions are not here any more: they belong to the Preflight step, because a
# machine that cannot take this install should answer none of them. The step below
# prints the six-row table, stops on a blocker, asks about a derivative and a live
# session, and only then opens the wizard or runs ask_the_questions. Every package step
# after it reads the plan those wrote, so it can report a complete plan rather than
# discovering halfway through that it has nothing to install.
fatal_step "Preflight"                   preflight_report
if [ "$SESSION_MODE" = legacy ]; then
    fatal_step "Legacy v4 session" install_legacy_session_payload
    wizard_summary
    exit $?
fi
run_step   "yay (package path)"           prepare_yay
fatal_step "Chaotic-AUR repository"      setup_chaotic_aur
run_step   "Conflicting packages"        remove_conflicting_packages
fatal_step "Core packages"               install_core_packages
run_step   "Gaming packages"             install_gaming_packages
run_step   "Printer support"             install_printer_support_packages
run_step   "Bluetooth"                   install_bluetooth_packages
run_step   "Audio and video players"     install_audio_video_packages
run_step   "Optional packages"           install_optional_packages
run_step   "Icons and cursors"           install_icon_themes
run_step   "User directories"            update_user_directories
fatal_step "System upgrade"              upgrade_system
run_step   "Browser"                     install_browser
run_step   "Display brightness"          setup_ddcutil
run_step   "File manager"                configure_file_manager
fatal_step "Configuration payload"       deploy_configs
run_step   "Backup configuration"        copy_backup_configs
run_step   "Saved session theme"          render_session_theme
run_step   "Nvidia startup flags"        update_hypr_startup_config
run_step   "File permissions"            set_permissions
run_step   "Dolby PipeWire profile"      apply_dolby_pipewire_profile
run_step   "Experimental shell"          install_dynamic_shell
run_step   "Bundled shell fonts"         install_dynamic_fonts
run_step   "Default login engine"         select_default_engine
run_step   "Session commands on PATH"    install_repo_commands
run_step   "Session PATH"                install_session_path
run_step   "Menu entry"                  install_menu_entry
run_step   "Wallpapers"                  deploy_wallpapers
if [ "$THEME_SELECTION" = none ]; then
    run_step "Dynamic theme packs" skip_dynamic_themes
else
    run_step   "Dynamic theme packs"         deploy_dynamic_themes
fi
fatal_step "Login manager"               install_greeter
if [ "$SESSION_MODE" = all ] && ! install_legacy_session_payload; then
    echo "Legacy v4 session failed; review its install log. Re-run ./install.sh --resume after fixing the reported cause." >&2
    exit 20
fi

echo ""
echo "--------------------------------------------------------"
printf '%sAll %d steps have run.%s\n' "$BOLD" "$STEP_NUMBER" "$ALL_OFF"
printf 'Check this machine at any time, as yourself, with:\n'
printf '  %s/scripts/iarch-check.sh%s\n' "$REPO_DIR" "$ALL_OFF"
echo "The manifest of files this installer created is at:"
echo "  $(install_manifest_path)"
if [ -n "$PLAN_FILE" ] && [ -f "$PLAN_FILE" ]; then
    echo "The choices this run made are at:"
    echo "  $PLAN_FILE"
fi
echo "--------------------------------------------------------"

wizard_summary
install_status=$?

prompt_reboot

exit "$install_status"
