#!/usr/bin/env bash
# Copyright (C) 2026 Safari — GPL-3.0-or-later
# Fedora adapter for the single install.sh entry point. No COPR/RPM Fusion remotes.
set -Eeuo pipefail
export LC_MESSAGES=C LANG=C
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
PREFLIGHT_ONLY=0
ASSUME_YES=0
while (($#)); do
    case "$1" in
        --preflight-only) PREFLIGHT_ONLY=1 ;;
        --yes|-y) ASSUME_YES=1 ;;
        --help|-h)
            printf 'Usage: ./install.sh [--yes] [--preflight-only] [--help]\\n'
            printf '  --yes             Take safe advertised defaults; never consents to a third-party source.\\n'
            printf '  --preflight-only  Print the read-only Fedora report and exit.\\n'
            exit 0
            ;;
        --yay|--browser|--gaming|--printer|--audio|--players|--optional|--easyeffects|--dolby|--browser=*|--gaming=*|--printer=*|--audio=*|--players=*|--optional=*)
            echo "Note: $1 is deprecated and ignored; the Fedora path installs only iArch requirements." >&2 ;;
        *) echo "ERROR: unknown argument '$1'." >&2; exit 2 ;;
    esac
    shift
done

if [[ $PREFLIGHT_ONLY == 1 ]]; then
    exec python3 "$SCRIPT_DIR/tools/preflight.py" --target fedora
fi
if [[ ${EUID:-$(id -u)} -ne 0 ]]; then
    echo "Run ./install.sh from your normal user; it will request targeted sudo." >&2
    exit 2
fi
if [[ -z ${SUDO_USER:-} || $SUDO_USER == root ]]; then
    echo "Could not identify the normal desktop user. Run ./install.sh with sudo from your account." >&2
    exit 2
fi
TARGET_USER=$SUDO_USER
TARGET_HOME=$(getent passwd "$TARGET_USER" | cut -d: -f6)
if [[ -z $TARGET_HOME || ! -d $TARGET_HOME ]]; then echo "Could not locate the desktop user's home." >&2; exit 2; fi

python3 "$SCRIPT_DIR/tools/preflight.py" --status --target fedora || {
    echo "Preflight did not pass. Review the report above; no changes were made." >&2
    exit 1
}
if [[ ! -t 0 ]]; then
    echo "This installation requires an interactive terminal. No changes were made." >&2
    exit 2
fi
printf '\nThis Fedora path installs only the iArch compositor, session runtime, portals, fonts and configuration.\n'
printf 'It uses already-enabled Fedora repositories only; it will not add COPR, RPM Fusion or other repositories.\n'
read -r -p "Continue? (y/N): " proceed || proceed=""
case "$proceed" in y|Y|yes|YES) ;; *) echo "Cancelled; nothing was changed."; exit 0 ;; esac

PACKAGES=(hyprland greetd tuigreet xdg-desktop-portal-hyprland xdg-desktop-portal-gtk
          qt6-qtwayland fish kitty starship google-noto-sans-fonts google-noto-emoji-fonts
          dejavu-sans-fonts pipewire wireplumber polkit-gnome gnome-keyring grim slurp
          wl-clipboard brightnessctl quickshell)
if [[ -d /sys/class/bluetooth ]] && find /sys/class/bluetooth -mindepth 1 -maxdepth 1 -print -quit | grep -q .; then
    read -r -p "Bluetooth adapter detected. Install Bluetooth support? (y/N): " bluetooth || bluetooth=""
    case "$bluetooth" in y|Y|yes|YES) PACKAGES+=(bluez bluez-tools blueman) ;; esac
fi
printf '\nRequired iArch packages from the configured Fedora repositories:\n  %s\n' "${PACKAGES[*]}"
if ! dnf install "${PACKAGES[@]}"; then
    echo "Package installation failed. No third-party repository was added; fix the named package/repository issue and rerun ./install.sh --resume." >&2
    exit 1
fi

CONFIG_DIR="$TARGET_HOME/.config"
SOURCE="$SCRIPT_DIR/.config"
if [[ ! -d $SOURCE/hypr ]]; then echo "This checkout has no iArch session configuration; stopping." >&2; exit 1; fi
BACKUP_SUFFIX="iarch-backup.$(date +%Y%m%d-%H%M%S).$$"
mkdir -p "$CONFIG_DIR"
for item in "$SOURCE"/*; do
    [[ -e $item ]] || continue
    name=$(basename -- "$item")
    if [[ -e $CONFIG_DIR/$name || -L $CONFIG_DIR/$name ]]; then
        cp -a -- "$CONFIG_DIR/$name" "$CONFIG_DIR/$name.$BACKUP_SUFFIX"
    fi
    cp -a -- "$item" "$CONFIG_DIR/$name"
    chown -R "$TARGET_USER:$TARGET_USER" "$CONFIG_DIR/$name"
done

GREETD=/etc/greetd/config.toml
if [[ -e $GREETD ]]; then cp -a -- "$GREETD" "$GREETD.$BACKUP_SUFFIX"; fi
install -d -m 0755 /etc/greetd
cat > "$GREETD" <<'EOF'
[terminal]
vt = 1

[default_session]
command = "tuigreet --cmd Hyprland"
user = "greeter"
EOF
if ! id greeter >/dev/null 2>&1; then useradd --system --home-dir /var/lib/greeter --shell /usr/sbin/nologin greeter; fi
systemctl enable greetd
printf '\nSetup is ready. Log out or reboot, then select Hyprland at the login screen.\n'
printf 'Backups use suffix %s. Undo with: ./install.sh --uninstall (review files first).\n' "$BACKUP_SUFFIX"
