<p align="center">
  <img src="assets/branding/iarch-logo.svg" alt="iArch by Safari logo" width="128" height="128">
</p>

# iArch by Safari

<p align="center">
  A glass Hyprland desktop for Arch Linux and Fedora: blurred translucent surfaces,
  real animation curves, and a settings app that writes your choices down instead of
  asking you to edit dotfiles. Built on Noctalia v5.
</p>

<p align="center">
  <img src="https://img.shields.io/github/license/darksafari6/iarch-by-safari" alt="License">
  <img src="https://img.shields.io/github/last-commit/darksafari6/iarch-by-safari" alt="Last commit">
  <img src="https://img.shields.io/github/stars/darksafari6/iarch-by-safari" alt="Stars">
  <img src="https://img.shields.io/github/actions/workflow/status/darksafari6/iarch-by-safari/iarch-checks.yml" alt="CI checks">
</p>

## Screenshots

<p align="center">
  <img src="assets/wallpapers/desktop-tokyo-night.webp" alt="iArch by Safari desktop with a Tokyo Night-style palette and the Noctalia bar" width="49%">
  <img src="assets/wallpapers/desktop-red.webp" alt="iArch by Safari desktop with a red wallpaper and the top bar" width="49%">
</p>

Nothing else is shown as a screenshot: a picture of something nobody has looked at on a
real session would be a promise — see [`docs/LIVE-TEST.md`](docs/LIVE-TEST.md).

A short video tour of the session is on YouTube: <https://www.youtube.com/watch?v=HJhm0aT3lNw>.

## Features

| Feature | What it does | Status |
| :--- | :--- | :--- |
| Glass surfaces | Blurred translucent bar, dock, Control Center, Settings and notifications; rounded corners, 2 px borders, inactive windows at 90% opacity | Ships today |
| Animations | Eight animation leaves on four hand-tuned bezier curves | Ships today |
| Keyboard shortcuts | Every letter of the three layers a letter may live in is allocated, each binding described | Ships today; table in [`docs/SHORTCUTS.md`](docs/SHORTCUTS.md) |
| Shortcut overlay (Super+H) | Press a key, see every shortcut on screen | `Super+H` opens the glass overlay (`services/Shortcuts.qml`); whether it takes keyboard focus needs a session (`UI-02`) |
| Settings app | GTK4 + libadwaita window that edits `~/.config/iarch/`, regenerates your configuration and reloads the session | Part 4 |
| Presets | A lower-cost Performance overlay that only ever changes values of settings the shipped profile already has | CLI ships today (`tools/profile_preset.py`); switching in-session is later |
| Six Dynamic themes | `iarch-theme apply <id>`: six packs, each with its own palette, bar, overview, two sidebars, animation preset, 4K wallpaper and three synthesized sounds | All six validate and render; every one is `partial` until compared against the PDF's screenshot on a session (`THEM-01`) |
| Left sidebar panels | A media card with a seek bar, a picture picker over `~/Pictures`, a rotating quote card, and an assistant that only talks to a model on `127.0.0.1` | Built and tested through Node; never drawn on a session (`THEM-05`, `PANEL-01`, `PANEL-02`); sounds never heard on a speaker (`THEM-06`) |
| Self-check | One read-only command saying whether this checkout is installed and working here, naming the fix for each finding | `./scripts/iarch-check.sh`; never run on an installed machine (`VA-11`) |
| Game mode | One switch that turns off blur, glow, inactive dimming and every animation, saves what they were, and puts them back | Ships today on `Super+Ctrl+G` (`iarch-gamemode toggle`); the latency saving is not measured (`PERF-01`) and no key has been watched on a session (`KB-06`) |
| Focus mode | Do Not Disturb, caffeine, and every unfocused window dimmed | Ships today on `Super+Ctrl+F` (`iarch-focus toggle`); it is runtime state, so a reload, a relogin or a theme change ends the dim |
| Contact page | Your name, role and links, rendered by the settings app | Defaults ship in `data/contacts.default.json`; the page is Part 4 |

Honest summary: the session, the installers, the configuration data and the checks are
real. The on-screen keyboard and a Settings page for themes are not built. Game mode and
focus mode are keys that run commands rather than buttons you click, and neither has been watched on a live session. Everything claimed but unproven is a row with an id in
[`docs/UNVERIFIED.md`](docs/UNVERIFIED.md); the order of work is in
[`docs/ROADMAP.md`](docs/ROADMAP.md).

## Requirements

**A fresh install, not a rescue.** Both installers change system-wide packages,
repositories, services and the login manager.

- **Arch Linux:** a fresh vanilla Arch install made with `archinstall`, choosing the
  **Hyprland** profile. Keep NetworkManager (the default backend) and leave **sddm**
  as the greeter — the installer replaces it with the Noctalia greeter on greetd.
  **BlackArch** works too: same `install.sh`, its repositories kept, packages through
  `yay`. **CachyOS, Manjaro and EndeavourOS are supported with a warning** — the installer
  asks once, or takes `--allow-derivative`, and says what is unverified (service names, a
  replaced greeter, a replaced mirrorlist). A machine with no `pacman`, a held
  `db.lck`, or Fedora is still refused before anything changes.
- **Fedora:** a fresh Fedora install from the Everything ISO, with the selections shown in
  [`assets/screenshots/fedora-install-selection.png`](assets/screenshots/fedora-install-selection.png).
  The installer enables three COPR repositories.
- **Privileges:** run it as yourself; it says so once and re-runs itself through `sudo`,
  keeping `SUDO_USER` so the install belongs to your account. [`SECURITY.md`](SECURITY.md)
  lists every privileged operation with the line it happens on.
- **Hardware:** blur and transparency cost GPU time. NVIDIA users accept the
  installer's prompt, or set `enable_nvidia_optional = true` in `.config/hypr/startup.lua`.

## Install

```bash
sudo pacman -S git                                  # Arch
git clone https://github.com/darksafari6/iarch-by-safari.git
cd iarch-by-safari
./install.sh --preflight-only                       # read-only: would this even run here?
sudo ./install.sh                                   # checks, then the wizard; it re-execs
```

On Fedora: `sudo dnf install git -y`, then `sudo ./fedora_install.sh`.

The path from a bare install to a verified session, with what each command should
print, is [`docs/LIVE-TEST.md`](docs/LIVE-TEST.md).

`install.sh` takes six switches: `--preflight-only` (the report, no root), `--plain` (the
text questionnaire instead of the wizard), `--answers FILE` (every answer from a file, no
screen), `--allow-derivative` (accept an Arch derivative without the question), `--yes` (the
advertised default at every prompt — *not* "yes to everything": the removal prompt's default
is no) and `--yay` (repository packages through `yay`; BlackArch does this by default).
`--help` prints them; an unknown argument is a refusal with exit status 2.

**What the run looks like.** Step 1 checks the machine before asking anything: six rows —
system, package manager, live session, graphics, network, free space — and a problem row
stops the run. A derivative (EndeavourOS, Manjaro, CachyOS) is a warning and one question;
live media offers to print the report and stop. Then the wizard asks one thing that decides
the rest — **Recommended**, **Minimal** or **Custom** — and writes
`~/.local/state/iarch/install-plan.json`; the install is still the same bash steps.
`--plain` asks the old prompts, and NVIDIA is not asked when the PCI bus answered it.

`install.sh` then runs **30 numbered steps**, each printing `✓ done`, `– skipped:
<reason>` or `✗ failed: <reason>`; a failure says why, what is safe and what retries it.
Every replaced file is backed up with a `.bak.<timestamp>` suffix, every created file is
in `~/.local/state/iarch/install-manifest.txt`, and the report is `preflight.json` beside
it.

**A run on an up-to-date machine installs nothing.** Every package step goes through
`lib/packages.sh`, which refreshes the sync databases once, asks `pacman -Qu` what is
actually out of date, prints the plan (`install 3, update 1, current 84`) and passes
`--needed`.

**`--dry-run` does not exist yet**: it is scheduled with the rest of Part 6 (`INS-03`), so
until then the way to see what will happen is [`SECURITY.md`](SECURITY.md) plus a machine
you can reinstall.

**When it finishes, check it** — one read-only command, no root:

```bash
./scripts/iarch-check.sh            # human report
./scripts/iarch-check.sh --json     # the same findings, for a bug report
```

Every finding is `ok`, `warn` or `fail`, and a warning names the fix. A missing `grim`
is a warning; a pack whose `motion.json` is gone, a sound that is not the
48 kHz/16-bit/mono it declares, or a selection naming a pack that is not installed is a
failure, because each means a step did not take effect. Then the theme half:

```bash
iarch-theme list                     # six partial + the reference
iarch-theme apply gold-noir          # applies, verifies, plays the switch sound
iarch-theme rollback                 # puts back exactly what was there
```

`partial` means the pack validates, renders and applies, and nobody has compared it
against the PDF on a session — the 25-row checklist in
[`docs/themes/`](docs/themes/) for each theme.

## Shortcuts

The full table is in [`docs/SHORTCUTS.md`](docs/SHORTCUTS.md), generated from the same
record your session's keyboard map is, so neither can drift from the other. The ones
worth knowing first:

| Keys | What it does |
| :--- | :--- |
| `SUPER + RETURN` | Terminal |
| `SUPER + D` | Application launcher — `/calc`, `/emo`, `/pan`, `/wall`, `/session`, `/win` |
| `ALT + TAB` | Window switcher, most-recently-used first |
| `SUPER + I` | Control Center |
| `SUPER + T` | Settings |
| `SUPER + L` | Lock screen |
| `SUPER + 1`–`0` | Switch workspace (`SUPER + SHIFT + 1`–`0` moves the window) |
| `SUPER + A` | Annotate a screenshot |
| `SUPER + H` | Shortcut overlay — the key is bound and the glass overlay is built; a session has never watched it take focus (`UI-02`, Part 7) |

## Customization

Your settings live in `~/.config/iarch/`, and the repository ships the defaults
they are merged over in [`data/`](data/). After installing, you edit your copy,
never the checkout — an edit to the repository is lost at the next update.

| To change | Edit |
| :--- | :--- |
| Monitors, resolution, scaling | `.config/hypr/monitors.lua` |
| Keybindings | `~/.config/iarch/keybinds.json` (your differences), then `iarch-keybinds generate --write` |
| Border, rounding, gaps, blur, opacity | `.config/hypr/themes/theme.lua` |
| Shell colours | `.config/noctalia/palettes/iarch-midnight.json` |
| Terminal colours and font | `.config/kitty/` and `.config/starship.toml` |
| System information layout | `.config/fastfetch/config.jsonc` |
| Idle timeouts and the pre-action fade | `[idle.behavior.*]` in `.config/noctalia/config.toml`, generated: edit `PROFILE` in `iarch/cli/render_noctalia.py`, then re-run it |
| Lock screen colours, blur and fade | `render_noctalia.py` for the shell's `[lockscreen]`, `render_hyprlock.py` for the fallback |
| Login screen colours and wallpaper | Not a file in this repository. It is the shell's Sync: `noctalia msg greeter-sync`, then log out. See [`docs/glass-experience.md`](docs/glass-experience.md#the-login-screen) |

Files that begin `-- GENERATED BY iArch. DO NOT EDIT.` are written from your settings;
editing them directly is how work gets lost. The rules are in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md); theme gates and assets in
[`docs/THEMES-MILESTONES.md`](docs/THEMES-MILESTONES.md) and
[`docs/THEMES-ASSETS.md`](docs/THEMES-ASSETS.md).

To try the lower-cost preset and roll it back: `python3 tools/profile_preset.py apply
performance --config ~/.config/noctalia/config.toml`, then `revert` with the same path.

## Uninstall and rollback

```bash
./uninstall.sh
```

Two halves, because they are two kinds of undo. The first restores the timestamped
backups it finds in `~/.config` and says which it restored and which it left alone. The
second reads `~/.local/state/iarch/install-manifest.txt` and removes exactly the files
the installer recorded, after asking — a directory is reported rather than deleted and a
relative path is refused. `IARCH_DRY_RUN=1` changes nothing; `IARCH_ASSUME_YES=1` skips
both questions. Generated files keep their last five versions under
`~/.local/state/iarch/backups/`. A theme applied in a session is undone with
`iarch-theme rollback`, which is the one undo that does not need this script.

What it does **not** do: remove packages, disable services it enabled, or undo the
`/etc/pacman.conf` and COPR changes. It does not switch the display manager back either
— that needs root — but it reads `~/.local/state/iarch/display-manager-before.txt`,
written *before* the switch, and prints the `systemctl` commands with the unit names
filled in. Running them is manual by design; see [`SECURITY.md`](SECURITY.md).

## Troubleshooting

| Symptom | What to do |
| :--- | :--- |
| Nothing to check against | `./scripts/iarch-check.sh` first: it says whether the install is here and names the fix for each finding. `bash scripts/iarch-healthcheck.sh` then reports the shell, compositor and audio without changing anything |
| Black screen or no login prompt after install | Switch to a TTY, then `sudo systemctl disable greetd && sudo systemctl enable sddm`. [`InstallNotes.md`](InstallNotes.md) has the long-form notes, and [`docs/LIVE-TEST.md`](docs/LIVE-TEST.md) the step-by-step path |
| Shell looks wrong or refuses a setting | Run `noctalia config validate`; GUI overrides in `~/.local/state/noctalia/settings.toml` win over the shipped profile |
| Terminal font or cursor theme is not what the config says | Neither installer provides `JetBrainsMono Nerd Font Mono` yet (`TP-13`), so the terminal falls back to a system monospace. Bibata is installed on Arch by the installer's *Icons and cursors* step, as `bibata-cursor-theme-bin` from the AUR, and added on Fedora, its name unverified (`TP-18`). Install a Nerd Font package, or let the defaults stand |
| Screen does not lock by itself | Idle is the shell's, not `hypridle`'s: `[idle.behavior.lock]` in `~/.config/noctalia/config.toml` locks after 900 s and `screen_off` follows at 960 s, both only while the shell runs. `SUPER + L` locks immediately. `.config/hypr/hypridle.conf` ships **unlaunched** on purpose — starting it beside the shell means two daemons racing to lock and suspend the same session — so if the shell is not running, add `hypridle` to the `exec_once` list in `.config/hypr/startup.lua` *and* disable every `[idle.behavior.*]` entry. See [`docs/glass-experience.md`](docs/glass-experience.md) |
| Login screen does not match the session | Appearance reaches it only through Sync, which is manual: `noctalia msg greeter-sync`, or Settings → Security → Noctalia Greeter → **Sync Now**, then log out |
| Numeric keypad is off at the login screen | The greeter does not read Hyprland's `input {}`, and it locks Num Lock only when `/var/lib/noctalia-greeter/greeter.toml` says `numlock = true` — whatever its own documentation claims. The session's `numlock_by_default = true` does not reach it |
| A shortcut does nothing | Check it in [`docs/SHORTCUTS.md`](docs/SHORTCUTS.md). An *unverified* note there does not mean the thing is unbuilt — it means the key has never been pressed on a session, because there was no compositor where this was written; rows `KB-01`–`KB-16` are what each waits on. To change a key, see [`docs/CUSTOMIZING-SHORTCUTS.md`](docs/CUSTOMIZING-SHORTCUTS.md) |
| The whole keyboard map broke after a change | `Ctrl+Alt+R` re-applies the shipped map, or `python3 iarch/cli/iarch_keybinds.py reset --all` from a terminal — it backs your override up first. If the config fails so hard that no bind registers, the compositor trips its own emergency mode: `Super+Q` for a terminal, `Super+M` to exit. See [`docs/CUSTOMIZING-SHORTCUTS.md`](docs/CUSTOMIZING-SHORTCUTS.md#getting-back-to-the-map-that-ships) |

Please open an issue with the output of the healthcheck script. Hardware
differences are the main source of unproven claims here, so a report from a real
machine closes one.

## Credits & License

iArch by Safari is licensed under GPL-3.0; the complete text is in
[`LICENSE.txt`](LICENSE.txt). It builds on open-source projects, each credited with
its license and copyright holder in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

It began as Safari's personal Arch dotfiles, published earlier on GitLab under the
names minimaLinux and minimaDots. This repository is that same continuing work
under its current name; the older names survive only as identifiers other programs
match on and in the historical documents under [`legacy/`](legacy/).

| | |
| :--- | :--- |
| How the repository is organised | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| Contributing, and the checks to run | [`CONTRIBUTING.md`](CONTRIBUTING.md) |
| Reporting a security problem | [`SECURITY.md`](SECURITY.md) |
| What changed, newest first | [`CHANGELOG.md`](CHANGELOG.md) |
| The settings window, and the rules it is built under | [`docs/SETTINGS-APP.md`](docs/SETTINGS-APP.md) |
| Changing a key, and what the checker refuses | [`docs/CUSTOMIZING-SHORTCUTS.md`](docs/CUSTOMIZING-SHORTCUTS.md) |
| Where the design numbers live | [`docs/DESIGN-SYSTEM.md`](docs/DESIGN-SYSTEM.md) |
| Claims not proven yet | [`docs/UNVERIFIED.md`](docs/UNVERIFIED.md) |
| The frozen legacy v4 session | [`legacy/docs/V4-SESSION.md`](legacy/docs/V4-SESSION.md) |
