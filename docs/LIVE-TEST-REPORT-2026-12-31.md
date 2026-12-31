# First live experience — evidence record

**Record label:** 2026-12-31 (requested filename). **Evidence date:** the supplied verification note is dated 2026-12-30; its included installer follow-up is also dated 2026-12-30. The supplied artifacts have 2026-12-31 filesystem timestamps. These date sources differ; no new live-machine test was run while preparing this document.

**Repository version:** `0.8.0` (`VERSION`). **Machine:** the checked-out verification note identifies the installed configuration under `/home/safari/.config/hypr/`, and its checkout under `/home/safari/Downloads/dust/git/iarch-by-safari`. Distro, GPU model, and the precise installation command/method are **not identified in the available evidence**. The test shell was X11 (`XDG_SESSION_TYPE=x11`, `DISPLAY=:0.0`); `WAYLAND_DISPLAY` and `HYPRLAND_INSTANCE_SIGNATURE` were unset, no Hyprland process was found, and `/dev/dri` was absent. The installed Hyprland reported **0.57.2**. The evidence does not establish that this was a booted Hyprland desktop.

The installer was run on the target machine before the read-only checks; the available diagnosis says it stopped during the login-manager step after partial deployment. The exact original invocation and full command transcript were not included in the evidence available for this report. Do not treat the command inventory below as a complete shell history.

## What happened in the installer run

The supplied diagnosis reports 15 steps done, one skipped, and two failed; output reached `[18/17] Login manager`. Seven previous config paths were preserved with timestamped `.bak` suffixes; a manifest recorded 26 created paths. The login-manager step failed before greeter setup or an SDDM-to-greetd switch. The supplied run also reported `Saved session theme` failed. Its underlying Python stderr was not present, so the precise cause is unknown. Wallpapers, CLI wrappers, session PATH and a menu entry had been installed by that point.

Current repository behavior checked on 2026-12-05:

| Issue seen/reported | Current status | What evidence says |
| --- | --- | --- |
| Existing Noctalia greeter led to an AUR-consent failure | **Fixed in current code; live rerun open** | `confirm_required_third_party_source()` now sets `THIRD_PARTY_APPROVED=1` when it detects an installed greeter, before `install_greeter()` checks it. Tests cover the consent flow. The original machine was not rerun. |
| `Saved session theme` step failed | **Workaround in current code; original cause open** | The current renderer failure path reports captured diagnostics and writes a valid `forest-night` selection fallback, then records a skip instead of aborting. This does not prove why the earlier run failed or that live rendering now succeeds. |
| Fish PATH was not set for the live shell | **Workaround in current code; live shell check open** | The installer writes a session `environment.d` PATH entry and gives fish-specific login/profile guidance. It applies after a new login; no fish session was checked here. |
| Installer progress printed `[18/17]` | **Fixed in current code** | The total is computed from numbered flow calls and tests check the computed count. The original observed mismatch was a reporting issue. |
| Targeted pacman transaction risk after a sync refresh | **Fixed in current code; real transaction untested** | `lib/packages.sh` no longer uses `pacman -Sy`; it refuses targeted pacman/yay operations if `pacman -Quq` reports outdated packages or cannot be checked, and prints the full-upgrade instruction. Fake-command tests cover those refusals. |

## Available command results

These are the command/result pairs explicitly present in the supplied verification record or diagnosis. Exit status is included only where the record gave it.

| Command / inspection | Recorded result |
| --- | --- |
| `Hyprland --version` (version inspection; exact invocation not included) | Installed executable reported Hyprland `0.57.2`. |
| `Hyprland --verify-config --config ~/.config/hypr/hyprland.lua` | Exit 0; `config ok`. It printed `[iarch] generated theme is not present; keeping the glass fallback`. Verify-only output also said the Hyprland Socket 2 could not be bound and IPC would not work; no compositor was running. |
| `iarch-keybinds check` | Exit 0; 129 bindings, zero conflicts, zero errors, zero warnings. This validates data, not actual keypresses. |
| `./scripts/iarch-check.sh --json` | 44 ok, 2 warn, 0 fail. Warnings: saved theme selection file absent (repository default used); optional `swaync` absent (feature that uses it stays hidden). |
| `./scripts/iarch-healthcheck.sh` | Noctalia executable found at `/sbin/noctalia`; `noctalia config validate` passed; no active Hyprland session, session-only checks skipped; PipeWire user service inactive; WirePlumber inactive or not installed. |
| `iarch-theme current` | Forest Night (`forest-night`) reported as repository default; `~/.config/iarch/theme.json` selection file absent. |
| `iarch-theme apply forest-night --dry-run` | Exit 0; planned generated Hyprland theme, Noctalia palette, Kitty theme and other projections; dry-run wrote no files. At inspection, generated Hyprland theme, Noctalia active palette and Kitty theme output were absent. |
| `hyprctl version` | Exit 1; `HYPRLAND_INSTANCE_SIGNATURE not set! (is hyprland running?)`. |
| Environment inspection | X11 (`DISPLAY=:0.0`, `XDG_SESSION_TYPE=x11`); no `WAYLAND_DISPLAY`, no Hyprland process, no `/dev/dri`. |
| Isolated render of a copied config (exact command not supplied) | Five files rendered, exit 0. This did not reproduce the general renderer failure; it does not identify the original live failure. |

### Meaning of the two self-check warnings

1. **Theme selection file missing:** the user has not saved a theme choice at `~/.config/iarch/theme.json`; the tooling uses Forest Night as a repository default. The live check does not say a theme was selected and applied. Hyprland's generated theme projection was missing and the config retained its glass fallback.
2. **`swaync` missing:** this is reported as an optional component, not a failed self-check. The feature using `swaync` remains hidden; the check did not install it or test notifications.

## Verification status (version 0.8.0)

| Status | Check | Evidence and date |
| --- | --- | --- |
| **Verified live (read-only checks on installed files)** | Installed Hyprland Lua config parses | `Hyprland --verify-config --config ~/.config/hypr/hyprland.lua`, exit 0, `config ok`; evidence note dated 2026-12-30. This was not a running session. |
| **Verified live (read-only checks on installed files)** | Keybinding record is internally valid | `iarch-keybinds check`: 129, 0 conflicts/errors/warnings; 2026-12-30. |
| **Verified live (read-only checks on installed files)** | Self-check and Noctalia config validation | `./scripts/iarch-check.sh --json`: 44/2/0; `./scripts/iarch-healthcheck.sh`: Noctalia config passed, warnings and session limitations above; 2026-12-30. |
| **Verified by automated tests only** | Consent behavior, renderer fallback, step count, fish PATH guidance, package consistency refusal, installer exit/report behavior | Repository tests, static analysis and CI results listed in `docs/PART-PROGRESS-LIVEDOCS.md`; none substitute for real install, package transaction or login. Current implementation evidence checked 2026-12-05. |
| **Not yet verified** | Hyprland session visuals; every shortcut on actual input; lock screen; notifications; bar; dock; live wallpapers | No running Hyprland/Wayland session or `/dev/dri` was available in the recorded check. |
| **Not yet verified** | Fedora installation | No Fedora live install evidence was supplied. |
| **Not yet verified** | Fresh-VM install | No fresh-VM installation evidence was supplied. |
| **Not yet verified** | Greeter boot/login, actual theme apply, fish login PATH, real pacman/AUR transaction, audio playback | Not performed or not evidenced in the supplied record. |

## Conclusion

What worked in the recorded live environment was configuration parsing, keybinding-record validation, the repository self-check with two warnings, and Noctalia configuration validation. It was an installed-file/config verification in an X11 shell, not a graphical desktop demonstration. No claim is made about the Hyprland visuals, a successful greeter login, a complete installer run, or a boot path.

The available record does not name the distro, GPU, exact installer invocation, or full command history. Those fields are intentionally left unknown rather than inferred from the package paths or configuration. No new live-machine validation was performed for this report.
