# Installer security model and boundaries

This is a description of code paths and safeguards in repository version `0.8.0`, not an audit result. The code has **not been independently audited**. Package-manager signatures, upstream projects, configured repositories and the host itself are outside this repository's control.

## Privilege and why

`install.sh` runs the read-only `--preflight-only` and `--dry-run` modes before elevation. For a normal install it re-executes itself with `sudo` because package installation, selected system files, service enablement, user creation, and login-manager configuration require administrative privileges. It identifies the invoking non-root account and uses `sudo -u` for user-owned files, user commands, and AUR helper work. The Fedora adapter uses root for `dnf`, system configuration, service operations and system-owned session files. No script is a sandbox: user consent and preflight do not make arbitrary machine state predictable.

## Paths and state the installers may touch

Exact paths depend on selected options, the installed distribution, pre-existing state, and which steps succeed. The main paths visible in the current code include:

| Path / area | Purpose |
| --- | --- |
| Target user's `~/.config/` | Selected staged session configuration and application settings; existing managed top-level config paths are copied to timestamp-suffixed sibling backups before replacement. |
| Target user's `~/.local/bin/`, `~/.local/share/applications/`, `~/.local/share/icons/`, `~/.local/share/wayland-sessions/` | CLI links/wrappers, application entry/icon, and a per-user Hyprland session entry when needed. |
| Target user's `~/Pictures/Wallpapers/iArch by Safari/` | Installer copies committed wallpaper assets when that step is selected/run. |
| Target user's `~/.local/state/iarch/` | Install plan, install manifest, preflight/report output, display-manager state, package audit/run state and restore data. Generated-file restore points are under `backups/`. |
| `/etc/greetd/config.toml`, `/usr/share/wayland-sessions/` | Login-manager configuration and optional system-wide Hyprland session entry. Existing greetd configuration is backed up before replacement in the relevant path. |
| System package database and package-owned files | Packages installed through `pacman`/`yay` on Arch-family systems or `dnf` on Fedora. The installer does not own files managed by those package managers. |
| Services and system accounts | `systemctl enable` for selected services (notably greetd, and Bluetooth when selected); the greeter account may be created if absent. |

This is not an exhaustive file-by-file manifest of every branch. Inspect `install.sh`, `lib/installer-modes/`, and `lib/stage-v5-config.sh` for the selected path before running. The README's uninstall description lists changes it does not reverse.

## Network sources and third parties

- Arch repository packages are resolved by `pacman` against the machine's configured repositories. Where the `yay` path is selected, `yay` uses those repositories and may resolve explicitly selected AUR targets.
- The Noctalia greeter is the current primary installer's AUR third-party package path. If it is not already installed, the installer displays package/source and requires explicit consent. `--yes` is not consent; absent/declined consent skips the optional greeter. If a greeter is already installed, current code marks the source as not needed and allows the greeter configuration step to proceed.
- Fedora packages come from repositories enabled on the machine and passed to `dnf`; the current Fedora adapter does not add COPR or RPM Fusion repositories.
- The explicit legacy v4 mode can clone Noctalia source from GitHub and use an AUR helper for `noctalia-qs`; its separate consent prompt states the GitHub/AUR source. Review that mode independently if selecting it.
- Install-time network access is therefore mediated by package managers, AUR helpers, or the legacy Git clone path. Preflight can also test network availability. This documentation does not claim that those upstream sources are trustworthy or that every request is content-pinned.

## Pins, checksums, and package integrity

The legacy v4 path checks the cloned Noctalia source against commit `55e9b3735d78aef8fdab49d3d3d7d31d81628b49`. Current repository data and generated assets have schema/format/provenance tests, but those checks are not a universal cryptographic checksum policy for downloaded dependencies. No claim is made that all downloads are pinned or independently checksummed. Arch and Fedora package authenticity is delegated to the configured package manager/repository signature mechanisms; the installer does not replace those mechanisms.

## Deliberate limits and safeguards

Code safeguards include read-only preflight/dry-run paths, explicit prompts for third-party sources, refusal to silently accept AUR consent via `--yes`, scoped target-user operations, backups/manifest tracking, and refusing targeted Arch transactions when `pacman -Quq` reports outdated installed packages or cannot be checked. No standalone `pacman -Sy` is run by the current package library.

The normal installer does not pipe a `curl` response into a shell. It does not silently consent to an AUR build. It does not collect or store the user's sudo password; `sudo` itself handles authentication. Declining an optional greeter does not mean the rest of an installation is rolled back. The installer also does not automatically remove packages or guarantee restoration of every service/repository/login-manager change; consult the uninstall documentation before use.

## Settings application launch boundary

The repository-local `iarch-settings` launcher (`scripts/iarch-settings.sh`) resolves its own checkout and adds only that checkout's `iarch/settings-app` and repository root to `PYTHONPATH`, retaining any existing value. The root is needed for the settings services that import the sibling `iarch.cli` modules. This was checked with `bash -n`, the launcher packaging tests, and `scripts/iarch-settings.sh --describe` on 2026-12-05; in this environment the latter reaches the intended missing-GTK diagnostic instead of failing with `ModuleNotFoundError: No module named 'iarch'`.

This path adjustment does **not** elevate privileges, fetch code, or change configuration. It makes the checkout's Python packages importable to that process. It is not a security audit, and it does not establish that a separately installed Python console-script distribution contains the CLI modules; use the repository-linked launcher described by the installer unless packaging is changed and verified. The settings window's service actions can still change the invoking user's managed configuration when explicitly requested, so review the feature-specific confirmation and backup behavior before use.

## Not independently audited

No independent security audit or penetration test is represented here. No claim is made about the security of the operating system, upstream packages, AUR PKGBUILDs, GitHub source, Python dependencies, repository mirror configuration, package hooks, all paths/branches, or the user's machine. Automated tests and static checks only exercise the cases they cover. The safeguards above reduce or disclose particular risks; they do not establish a guarantee.
