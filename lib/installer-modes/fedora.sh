#!/usr/bin/env bash
# Copyright (C) 2026 Safari — GPL-3.0-or-later
# Fedora adapter for the single install.sh entry point. No COPR/RPM Fusion remotes.
set -Eeuo pipefail
export LC_MESSAGES=C LANG=C
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
if [[ -r "$SCRIPT_DIR/branding/product.env" ]]; then . "$SCRIPT_DIR/branding/product.env"; fi
IARCH_PRODUCT_NAME=${IARCH_PRODUCT_NAME:-iArch by Safari}
IARCH_PRODUCT_TAGLINE=${IARCH_PRODUCT_TAGLINE:-Glass Hyprland desktop session for Arch Linux and Fedora}
PREFLIGHT_ONLY=0
ASSUME_YES=0
FEDORA_ARGS=("$@")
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
        --yay|--browser|--gaming|--printer|--audio|--players|--optional|--easyeffects|--dolby|--vlc_plugins|--flatpak_optional|--ddcutil|--browser=*|--gaming=*|--printer=*|--audio=*|--players=*|--optional=*|--vlc_plugins=*|--flatpak_optional=*|--easyeffects=*|--dolby=*|--ddcutil=*)
            echo "Note: $1 is deprecated and ignored; the Fedora path installs only iArch requirements." >&2
            case "$1" in --browser|--gaming|--printer|--audio|--players|--optional|--vlc_plugins|--flatpak_optional|--easyeffects|--dolby|--ddcutil)
                if (($# > 1)) && [[ $2 != --* ]]; then shift; fi ;;
            esac ;;
        *) echo "ERROR: unknown argument '$1'." >&2; exit 2 ;;
    esac
    shift
done

if [[ $PREFLIGHT_ONLY == 1 ]]; then
    exec python3 "$SCRIPT_DIR/tools/preflight.py" --target fedora
fi
if [[ ! -r "$SCRIPT_DIR/lib/iarch-common.sh" ]]; then
    echo "ERROR: lib/iarch-common.sh is missing; this checkout is incomplete." >&2
    exit 1
fi
if ! . "$SCRIPT_DIR/lib/iarch-common.sh"; then
    echo "ERROR: lib/iarch-common.sh could not be loaded." >&2
    exit 1
fi
if [[ $ASSUME_YES == 1 ]]; then
    # Read dynamically by iarch::ask_default from the sourced common library.
    # shellcheck disable=SC2034
    IARCH_ASSUME_YES=1
fi
if [[ ${EUID:-$(id -u)} -ne 0 ]]; then
    if ! command -v sudo >/dev/null 2>&1; then
        echo "This Fedora install needs root; install sudo or run ./install.sh as root." >&2
        exit 2
    fi
    exec sudo -- bash "$SCRIPT_DIR/install.sh" --distro fedora "${FEDORA_ARGS[@]}"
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
proceed=$(iarch::ask_default "Continue? (y/N): " n)
case "$proceed" in y|Y|yes|YES) ;; *) echo "Cancelled; nothing was changed."; exit 0 ;; esac

PACKAGES=(python3-gobject gtk4 libadwaita adwaita-icon-theme python3-pillow python3-jinja2 python3-jsonschema
          hyprland greetd tuigreet xdg-desktop-portal-hyprland xdg-desktop-portal-gtk
          qt6-qtwayland fish kitty starship thunar google-noto-sans-fonts google-noto-emoji-fonts
          google-noto-sans-cjk-fonts google-noto-naskh-arabic-fonts google-noto-nastaliq-urdu-fonts
          dejavu-sans-fonts pipewire wireplumber polkit-gnome gnome-keyring grim slurp ffmpeg
          wl-clipboard brightnessctl quickshell)
if [[ -d /sys/class/bluetooth ]] && [[ -n $(find /sys/class/bluetooth -mindepth 1 -maxdepth 1 -print -quit) ]]; then
    bluetooth=$(iarch::ask_default "Bluetooth adapter detected. Install Bluetooth support? (y/N): " n)
    case "$bluetooth" in y|Y|yes|YES) PACKAGES+=(bluez bluez-tools blueman) ;; esac
fi
printf '\nRequired iArch packages from the configured Fedora repositories:\n  %s\n' "${PACKAGES[*]}"
if ! dnf install "${PACKAGES[@]}"; then
    echo "Package installation failed. No third-party repository was added; fix the named package/repository issue and rerun ./install.sh --resume." >&2
    exit 1
fi

ACTUAL_USER=$TARGET_USER
ACTUAL_USER_HOME=$TARGET_HOME
REPO_DIR=$SCRIPT_DIR
CONFIG_DIR="$TARGET_HOME/.config"
SOURCE="$SCRIPT_DIR/.config"
render_session_theme() {
    local renderer="$REPO_DIR/tools/render_theme.py"
    if [ ! -f "$renderer" ]; then
        echo "ERROR: Theme renderer is missing: $renderer" >&2
        return 1
    fi
    if ! sudo -u "$ACTUAL_USER" env \
            HOME="$ACTUAL_USER_HOME" \
            XDG_CONFIG_HOME="$ACTUAL_USER_HOME/.config" \
            IARCH_CONFIG_DIR="$ACTUAL_USER_HOME/.config/iarch" \
            python3 "$renderer"; then
        echo "ERROR: Could not render the saved iArch theme." >&2
        return 1
    fi
    echo "Saved iArch session theme rendered without changing theme.json."
}

install_session_cli_tools() {
    local linker="$REPO_DIR/scripts/iarch-link-cli.sh"
    local env_dir="$ACTUAL_USER_HOME/.config/environment.d"
    local env_file="$env_dir/iarch-cli-path.conf"
    local expected='# Managed by iArch install.sh
PATH=$HOME/.local/bin:$PATH'

    if [ ! -f "$linker" ]; then
        echo "ERROR: CLI linker is missing: $linker" >&2
        return 1
    fi
    if ! sudo -u "$ACTUAL_USER" env HOME="$ACTUAL_USER_HOME" bash "$linker" --force; then
        echo "ERROR: Could not link the iArch CLI tools." >&2
        return 1
    fi
    if ! sudo -u "$ACTUAL_USER" mkdir -p "$env_dir"; then
        echo "ERROR: Could not create $env_dir." >&2
        return 1
    fi
    if [ -f "$env_file" ] && [ "$(cat "$env_file")" = "$expected" ]; then
        echo "iArch session PATH is already configured."
        return 0
    fi
    if [ -e "$env_file" ] || [ -L "$env_file" ]; then
        local backup
        backup="$env_file.bak.$(date +%Y%m%d-%H%M%S).$RANDOM"
        if [ -L "$env_file" ]; then
            if ! mv -- "$env_file" "$backup"; then
                echo "ERROR: Could not move the existing session PATH symlink; refusing to replace it." >&2
                return 1
            fi
        elif ! cp -p -- "$env_file" "$backup"; then
            echo "ERROR: Could not back up $env_file; refusing to replace it." >&2
            return 1
        fi
        echo "Backed up existing session PATH file to $backup"
    fi
    if ! printf '%s\n' "$expected" | sudo -u "$ACTUAL_USER" tee -- "$env_file" >/dev/null; then
        echo "ERROR: Could not write $env_file." >&2
        return 1
    fi
    chown "$ACTUAL_USER:$ACTUAL_USER" "$env_file" || return 1
    echo "Linked iArch CLI tools and added ~/.local/bin to the session PATH."
}

install_settings_menu_entry() {
    local app_id='dev.safari.iarch.settings'
    local source="$REPO_DIR/iarch/settings-app/$app_id.desktop"
    local logo="$REPO_DIR/assets/branding/iarch-logo.svg"
    local apps="$ACTUAL_USER_HOME/.local/share/applications"
    local icons="$ACTUAL_USER_HOME/.local/share/icons/hicolor/scalable/apps"
    if [[ ! -f "$source" || ! -f "$logo" ]]; then
        echo "ERROR: Settings desktop entry or icon is missing from this checkout." >&2
        return 1
    fi
    if ! sudo -u "$ACTUAL_USER" mkdir -p "$apps" "$icons"; then
        echo "ERROR: Could not create the settings menu directories." >&2
        return 1
    fi
    if ! install -m 0644 "$source" "$apps/$app_id.desktop" ||
       ! install -m 0644 "$logo" "$icons/$app_id.svg" ||
       ! chown "$ACTUAL_USER:$(id -gn "$ACTUAL_USER")" "$apps/$app_id.desktop" "$icons/$app_id.svg"; then
        echo "ERROR: Could not install the settings menu entry or icon." >&2
        return 1
    fi
    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database "$apps" >/dev/null 2>&1 ||
            echo "Warning: desktop database refresh failed for $apps." >&2
    fi
    echo "Installed iArch Settings in $apps."
}


if [[ ! -d $SOURCE/hypr ]]; then echo "This checkout has no iArch session configuration; stopping." >&2; exit 1; fi
BACKUP_SUFFIX="iarch-backup.$(date +%Y%m%d-%H%M%S).$$"
STAGED_CONFIG=$(mktemp -d)
if ! bash "$SCRIPT_DIR/lib/stage-v5-config.sh" "$SOURCE" "$STAGED_CONFIG"; then
    rm -rf -- "$STAGED_CONFIG"
    echo "Could not stage the v5 configuration. No config files were replaced." >&2
    exit 1
fi
mkdir -p "$CONFIG_DIR"
for item in "$STAGED_CONFIG"/*; do
    [[ -e $item ]] || continue
    name=$(basename -- "$item")
    if [[ -e $CONFIG_DIR/$name || -L $CONFIG_DIR/$name ]]; then
        cp -a -- "$CONFIG_DIR/$name" "$CONFIG_DIR/$name.$BACKUP_SUFFIX"
    fi
    cp -a -- "$item" "$CONFIG_DIR/$name"
    chown -R "$TARGET_USER:$TARGET_USER" "$CONFIG_DIR/$name"
done
rm -rf -- "$STAGED_CONFIG"

sudo -u "$TARGET_USER" xdg-user-dirs-update || echo "Note: user directory update was skipped."
sudo -u "$TARGET_USER" xdg-mime default thunar.desktop inode/directory || echo "Note: Thunar is not yet the default file manager."
render_session_theme || { echo "Could not render the saved session theme." >&2; exit 1; }
install_session_cli_tools || { echo "Could not install the iArch session commands." >&2; exit 1; }
install_settings_menu_entry || { echo "Could not install iArch Settings into the application menu." >&2; exit 1; }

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
printf '\nSetup is ready. Log out or reboot, then select Hyprland at the login screen for ${IARCH_PRODUCT_NAME}.\n'
printf 'Backups use suffix %s. Undo with: ./install.sh --uninstall (review files first).\n' "$BACKUP_SUFFIX"
