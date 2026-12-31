# Security policy

For a code-based description of privilege, paths, network sources, consent, pins and audit limits, see [`docs/SECURITY-MODEL.md`](docs/SECURITY-MODEL.md). It describes safeguards, not a guarantee; the code has **not been independently audited**.

## Reporting a problem

Report anything that could be exploited — a command that runs with privileges it
does not need, a path that lets an installer overwrite a file it should refuse, a
package fetched without verification — through GitHub's **private vulnerability
reporting** on this repository (`Security` → `Report a vulnerability`). If that
button is not available, open a normal issue and say only enough to be contacted;
do not post a working exploit in public.

There is no `security@` address and no bug bounty. The maintainer listed in
[`README.md`](README.md) reads every report. Expect an acknowledgement rather
than a fix deadline: this is one person's desktop configuration, published as
free software, with no support contract behind it.

Everything else — a package that is missing on your distribution, a keybind that
does nothing on your hardware, a document that contradicts the code — belongs in
a regular issue, or in [`docs/UNVERIFIED.md`](docs/UNVERIFIED.md) if it is a
claim nobody has proven yet.

## What the installers do with root

`install.sh` is the supported entry point. It dispatches Fedora to
`lib/installer-modes/fedora.sh`; `fedora_install.sh` remains a compatibility
launcher. These scripts are not sandboxed and change system state. Run them only
on a machine you are prepared to recover.

Before mutation, the Arch path runs `tools/preflight.py`; `./install.sh
--preflight-only` runs the read-only report without root. The Fedora adapter also
runs its read-only preflight before package installation. Relevant privileged
operations are:

| Operation | Where | Why it matters |
| :--- | :--- | :--- |
| Installs required packages with the distribution package manager | `install.sh`, `lib/packages.sh`; Fedora uses `dnf install` in `lib/installer-modes/fedora.sh` | Installs packages system-wide. On Fedora, only repositories already enabled are used; the adapter does not add COPR, RPM Fusion, or other repositories. |
| Uses the Arch User Repository helper for the optional Noctalia login greeter when it is not already installed | `install.sh`, `confirm_required_third_party_source`, `lib/packages.sh` | If the greeter is not already installed, the installer explains the AUR source and asks for explicit approval before the build; the AUR path is not silent by construction: the explicit question is a safeguard, and `--yes` does not grant this consent. Declining or lacking consent skips the optional login-screen setup, but earlier successful installer steps are not rolled back. |
| Optionally enables greetd as the login manager | `install.sh:2009`, `install.sh:2025`, `install.sh:2032`, `lib/installer-modes/fedora.sh:226`; records prior enabled units at `install.sh:1956` | AUR consent is requested before changes. Decline or failure skips the optional greeter and leaves the current display manager enabled; review recorded state before recovery. |
| Writes the managed user configuration and backs up replaced paths | `install.sh`, `lib/installer-modes/fedora.sh`, `lib/stage-v5-config.sh` | Configuration deployment changes files under the target user's home. Existing paths are copied aside before replacement; the Fedora adapter stages the explicit v5 payload rather than copying every checkout file. |
| Changes ownership on files it deployed | `install.sh:468`, `lib/installer-modes/fedora.sh:204` | Ownership changes are restricted to specific managed paths, not the entire home or `.config` tree. |

## What they deliberately do not do

- **No `curl | bash`.** Every script runs from a checkout you can read first.
- **No silent third-party repository enablement.** Fedora uses enabled repositories
  only. The Arch path asks before using the AUR for the optional greeter that is
  unavailable in configured repositories; decline or absent noninteractive consent
  skips it, and `--yes` does not imply consent.
- **No optional third-party application menus.** Deprecated installer flags and
  answer keys are ignored with a note rather than used to install unrelated apps;
  the retained plan booleans cover Bluetooth, NVIDIA, derivative confirmation,
  and explicit optional AUR greeter consent (`install.sh:733`).
- **No answers read out of a pipe.** The installer refuses to start an interactive
  flow without a terminal; `--answers` and `--yes` remain explicit noninteractive
  interfaces. Prompt helpers use their advertised defaults at end-of-input rather
  than retrying forever.
- **Backups before overwriting.** Managed configuration paths are copied aside
  before replacement, and the installer records managed files for recovery.
- **No blanket `chown -R` of a config tree.** Ownership changes are scoped to
  specific deployment targets.
