#!/usr/bin/env bash
# Copyright (C) 2026 Safari — GPL-3.0-or-later
# lib/packages.sh against a pacman and a yay that answer from files.
#
# There is no pacman, no yay and no Arch system in a CI runner or in the
# development sandbox, so the two binaries are stubbed and the questions asked
# of them are written down. What that proves is the decision this library makes
# -- which names reach a transaction, and that a machine which is already
# current reaches none -- and it is recorded in docs/UNVERIFIED.md that it has
# never been proven against the real package manager.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/bin"

cat > "$tmp/bin/pacman" <<'MOCK'
#!/usr/bin/env bash
# A pacman that answers from two files and writes down what it was asked.
printf '%s\n' "pacman $*" >> "$MOCK_LOG"
case "$1" in
    -Qq)
        shift
        [[ $# == 1 ]] || { printf 'mock: -Qq takes one name\n' >&2; exit 2; }
        if grep -Fxq -- "$1" "$MOCK_INSTALLED"; then exit 0; else exit 1; fi
        ;;
    -Quq)
        if [[ ${MOCK_FAIL_QU:-0} == 1 ]]; then printf 'database is locked\n' >&2; exit 2; fi
        cat "$MOCK_OUTDATED"
        exit 0
        ;;
    -S)
        printf '%s\n' "TRANSACTION $*" >> "$MOCK_LOG"
        exit 0
        ;;
esac
printf 'mock: unexpected operation %s\n' "$1" >&2
exit 2
MOCK

cat > "$tmp/bin/sudo" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' "sudo $*" >> "$MOCK_LOG"
if [[ ${1-} == -u ]]; then shift 2; fi
exec "$@"
MOCK

cat > "$tmp/bin/yay" <<'MOCK'
#!/usr/bin/env bash
printf '%s\n' "TRANSACTION yay $*" >> "$MOCK_LOG"
exit 0
MOCK

chmod +x "$tmp/bin/pacman" "$tmp/bin/sudo" "$tmp/bin/yay"
export PATH="$tmp/bin:$PATH"
export MOCK_LOG="$tmp/log" MOCK_INSTALLED="$tmp/installed" MOCK_OUTDATED="$tmp/outdated" MOCK_FAIL_QU=0
printf '' > "$MOCK_LOG"; printf '' > "$MOCK_INSTALLED"; printf '' > "$MOCK_OUTDATED"

# shellcheck source=../lib/packages.sh
# shellcheck source=lib/packages.sh
source "$repo/lib/packages.sh"

failures=0
assert_eq() {  # GOT WANT WHY
    if [[ $1 != "$2" ]]; then
        printf 'FAIL %s\n  want: %s\n  got:  %s\n' "$3" "$2" "$1" >&2
        failures=$((failures + 1))
    fi
}
transactions() { grep '^TRANSACTION' "$MOCK_LOG" || true; }
reset_mocks() {
    printf '' > "$MOCK_LOG"; printf '' > "$MOCK_INSTALLED"; printf '' > "$MOCK_OUTDATED"
    packages_invalidate_cache
    packages_set_installer pacman
}

# 1. Everything current: the plan says so and no transaction is opened at all.
reset_mocks
printf 'hyprland\nfish\nkitty\n' > "$MOCK_INSTALLED"
report=$(packages_install 'core' hyprland fish kitty 2>&1)
assert_eq "$report" '  core: 0 to install, 0 to update, 3 already current' \
    'an all-current machine must be told it is all-current'
assert_eq "$(transactions)" '' 'an all-current machine must open no transaction'

# 2. Any installed package outdated in the local sync database blocks targeted
#    repository and AUR transactions. Never refresh with -Sy or leave a partial upgrade.
reset_mocks
printf 'hyprland\nfish\n' > "$MOCK_INSTALLED"
printf 'fish\n' > "$MOCK_OUTDATED"
report=$(packages_install 'core' hyprland fish kitty waybar 2>&1 || true)
assert_eq "$(transactions)" '' 'outdated system state must block the targeted pacman transaction'
assert_eq "$(grep -c '^pacman -Sy$' "$MOCK_LOG" || true)" '0' 'the installer must not run pacman -Sy'
[[ "$report" == *'sudo pacman -Syu'* ]] || { printf 'FAIL missing full-upgrade recovery instruction\n' >&2; failures=$((failures + 1)); }

# 3. An outdated system also blocks AUR builds before yay runs.
reset_mocks
printf 'hyprland\n' > "$MOCK_INSTALLED"
printf 'hyprland\n' > "$MOCK_OUTDATED"
packages_set_installer pacman
packages_use_yay 'safari'
report=$(packages_aur_install greeter safari noctalia-greeter-git 2>&1 || true)
assert_eq "$(transactions)" '' 'outdated system state must block an AUR build too'
[[ "$report" == *'sudo pacman -Syu'* ]] || { printf 'FAIL missing AUR consistency instruction\n' >&2; failures=$((failures + 1)); }

# A failed consistency query is also a hard refusal, never an assumed clean state.
reset_mocks
MOCK_FAIL_QU=1
report=$(packages_install 'core' kitty 2>&1 || true)
assert_eq "$(transactions)" '' 'a failed package-state query must never begin installation'
[[ "$report" == *'Cannot verify package consistency'* && "$report" == *'database is locked'* ]] || {
    printf 'FAIL package-state query error must be surfaced\n' >&2; failures=$((failures + 1));
}
MOCK_FAIL_QU=0

# 4. Only missing, no outdated: the same on the other side.
reset_mocks
printf 'hyprland\n' > "$MOCK_INSTALLED"
packages_install 'core' hyprland kitty > /dev/null
assert_eq "$(transactions)" 'TRANSACTION -S --noconfirm --needed kitty' \
    'an empty outdated list must not add an empty argument'

# 5. Nothing installed at all: every target is installed, and --needed is still
#    passed, because the local database can move between the read and the write.
reset_mocks
packages_install 'core' hyprland fish > /dev/null
assert_eq "$(transactions)" 'TRANSACTION -S --noconfirm --needed hyprland fish' \
    'a fresh machine must install everything, still with --needed'

# 6. The three states are what the two queries say, and nothing else.
reset_mocks
printf 'hyprland\nfish\n' > "$MOCK_INSTALLED"
printf 'fish\n' > "$MOCK_OUTDATED"
packages_classify hyprland fish kitty > /dev/null 2>&1 || true
assert_eq "$(package_state kitty)" 'missing' 'a name absent from -Qq is missing'
assert_eq "$(package_state fish)" 'outdated' 'an installed name listed by -Qu is outdated'
assert_eq "$(package_state hyprland)" 'current' 'an installed name -Qu omits is current'

# 7. Consistency is checked once per run with the existing sync database and never refreshed.
reset_mocks
printf 'hyprland\n' > "$MOCK_INSTALLED"
packages_classify hyprland > /dev/null
packages_classify hyprland > /dev/null
assert_eq "$(grep -c '^pacman -Quq$' "$MOCK_LOG")" '1' 'system consistency should be checked once per run'
assert_eq "$(grep -c '^pacman -Sy$' "$MOCK_LOG" || true)" '0' 'sync databases must not be refreshed alone'

# 8. AUR targets have no age, so an installed one is left alone and a missing
#    one goes to yay as the unprivileged user, with --needed and no prompts.
reset_mocks
printf 'noctalia-greeter-git\n' > "$MOCK_INSTALLED"
packages_aur_install 'greeter' 'safari' noctalia-greeter-git > /dev/null
assert_eq "$(transactions)" '' 'an installed AUR target must not be rebuilt'
reset_mocks
out=$(packages_aur_install 'greeter' 'safari' noctalia-greeter-git ddcutil-service 2>&1)
assert_eq "$out" '  greeter: 2 to install, 0 already installed
  install: noctalia-greeter-git ddcutil-service' 'the AUR plan must name what it will fetch'
assert_eq "$(grep '^sudo' "$MOCK_LOG")" 'sudo -u safari yay -S --needed noctalia-greeter-git ddcutil-service' \
    'yay must run as the unprivileged user and preserve PKGBUILD review prompts'

# 9. The yay path: the same plan, the same --needed, executed by yay as the
#    unprivileged user. This is the whole difference between the two modes, so it
#    is asserted on the exact command line rather than on a substring.
reset_mocks
packages_set_installer pacman
packages_use_yay 'safari'
assert_eq "$(packages_using_yay && printf yes || printf no)" 'yes' \
    'a machine with yay and a user must be able to choose the yay path'
printf 'hyprland\n' > "$MOCK_INSTALLED"
printf '' > "$MOCK_OUTDATED"
packages_install 'core' hyprland kitty fish waybar > /dev/null
assert_eq "$(grep '^sudo' "$MOCK_LOG")" \
    'sudo -u safari yay -S --noconfirm --needed --answerclean None --answerdiff None kitty fish waybar' \
    'the yay path must perform the same transaction pacman would, as the user'
assert_eq "$(grep -c '^pacman -S ' "$MOCK_LOG")" '0' \
    'the yay path must not also hand the list to pacman'

# 10. An all-current machine opens no transaction in either mode.
reset_mocks
packages_set_installer pacman
packages_use_yay 'safari'
printf 'hyprland\nfish\n' > "$MOCK_INSTALLED"
packages_install 'core' hyprland fish > /dev/null
assert_eq "$(transactions)" '' 'choosing yay must not change the do-nothing case'

# 11. Asking for yay without yay installed is a refusal with a reason, and the
#     repository path stays on pacman: an install that loses its package manager
#     because of a preference is worse than the preference.
reset_mocks
packages_set_installer pacman
mkdir -p "$tmp/empty-bin"
# A PATH with no yay *or pacman*: the question is only whether yay resolves, and the
# library must not need pacman to answer it. The assignment is scoped to the two
# commands that ask rather than saved and restored around them, so a failure between
# the two cannot leave the rest of this suite running without a shell search path.
if out=$(PATH="$tmp/empty-bin" packages_use_yay 'safari' 2>&1); then
    failures=$((failures + 1)); printf 'FAIL asking for a missing yay must return 1\n' >&2
fi
assert_eq "$out" 'yay is not installed, so the repositories are installed with pacman.' \
    'a missing yay must say what it fell back to'
assert_eq "$(PATH="$tmp/empty-bin" packages_using_yay && printf yes || printf no)" 'no' \
    'a missing yay must leave pacman in place'

# 12. An empty user or an unknown installer is refused rather than silently used.
reset_mocks
packages_set_installer pacman
if packages_use_yay '' 2>/dev/null; then
    failures=$((failures + 1)); printf 'FAIL an empty user must be refused\n' >&2
fi
if packages_set_installer apt 2>/dev/null; then
    failures=$((failures + 1)); printf 'FAIL an unknown installer must be refused\n' >&2
fi
assert_eq "$(packages_using_yay && printf yes || printf no)" 'no' \
    'a refused request must not change the installer'

# 13. The AUR entry point is the same call, so a caller that names it gets the
#     repository behaviour rather than a second, differently-behaved transaction.
reset_mocks
packages_set_installer pacman
printf 'hyprland\n' > "$MOCK_INSTALLED"
packages_install_aur_first 'core' hyprland kitty > /dev/null
assert_eq "$(transactions)" 'TRANSACTION -S --noconfirm --needed kitty' \
    'packages_install_aur_first must install exactly what packages_install would'

if ((failures)); then
    printf '%d package test(s) failed.\n' "$failures" >&2
    exit 1
fi
printf 'Package state tests passed.\n'
