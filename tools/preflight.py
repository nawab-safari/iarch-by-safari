#!/usr/bin/env python3
"""Read-only hardware and environment report for iArch by Safari.

Nothing here changes anything: every probe is a read of /proc, /sys, a file under
/etc, or a command that only reports (`lscpu`, `lspci`, `nvidia-smi`, `pacman -Qq`,
`curl -I`). That is what makes it safe to run before the installer's first
privileged step, and what `install.sh` does with it.

Three outputs, one report:

* no flag       the same facts as prose, for a person deciding whether to install;
* `--json`      the report as JSON, which is what the installer writes to
                `~/.local/state/iarch/preflight.json` and records in its manifest;
* `--blockers`  one `BLOCKER:` or `WARN:` line per finding, and exit 1 if any
                blocker. `--from-report PATH` reads a JSON report already written
                instead of collecting a second one, so the decision and the file a
                person can read afterwards are the same facts.

A blocker is a fact that makes the run certain to fail rather than a judgement
about whether it should: this is not vanilla Arch Linux (every package array and
the AUR are Arch-only) and no other family applies, Fedora without dnf, another
package transaction holds
`/var/lib/pacman/db.lck`, or pacman is not there at all. Everything else is a
warning, including the outbound probe, because what it reaches is GitHub while
what the first step needs is `keyserver.ubuntu.com` and `cdn-mirror.chaotic.cx`
-- a machine behind an allowlist can fail one and serve the other, and refusing
it would be a guess dressed as a decision. For the same reason there is no
free-space floor: a threshold nobody measured is a number that cries wolf, and
the report prints both free spaces for a person to judge.

The report is about a machine, not about one installer: `distro_family` is `arch`,
`fedora` or `other`, and the findings that name pacman only apply to a machine
whose manager it is. That is what lets `fedora_install.sh` run the same read-only
step and get a report about itself rather than a blocker about the AUR.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys


def command(*args, timeout=5):
    if not shutil.which(args[0]):
        return None
    try:
        result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def read(path):
    try:
        return Path(path).read_text(encoding='utf-8', errors='replace').strip()
    except OSError:
        return ''


def os_info():
    result = {}
    for line in read('/etc/os-release').splitlines():
        key, sep, value = line.partition('=')
        if sep and key in ('ID', 'ID_LIKE', 'PRETTY_NAME'):
            result[key] = value.strip().strip('"\'')
    return result


#: Where the BlackArch repositories put their configuration when they are layered on
#: an Arch install. BlackArch's own ISO is Arch Linux plus these repositories; the
#: package manager, the package names and the AUR are identical, which is the whole
#: reason it can be supported without a second package table.
#: Read by collect(); listed here so the two paths are in one place.
BLACKARCH_MIRRORLIST = '/etc/pacman.d/blackarch-mirrorlist'


def collect(network=True):
    info = os_info()
    cpu = command('lscpu') or read('/proc/cpuinfo')
    cpu_line = next((line.split(':', 1)[1].strip() for line in cpu.splitlines()
                     if line.startswith(('Model name:', 'model name\t:', 'Hardware\t:')) and ':' in line), 'Unknown')
    memory = next((line.split(':', 1)[1].strip() for line in read('/proc/meminfo').splitlines()
                   if line.startswith('MemTotal:')), 'Unknown')
    try:
        disk_free = shutil.disk_usage(Path.home()).free
    except OSError:
        disk_free = None
    try:
        root_free = shutil.disk_usage('/').free
    except OSError:
        root_free = None
    pci = command('lspci', '-nn')
    gpus = [line.strip() for line in pci.splitlines()
            if any(x in line.lower() for x in ('vga compatible controller', '3d controller', 'display controller'))] if pci else []
    chassis = read('/sys/class/dmi/id/chassis_type')
    portable = chassis in {'8', '9', '10', '11', '12', '14', '18', '21', '30', '31', '32'}
    try:
        battery = any(read(p / 'type').lower() == 'battery' for p in Path('/sys/class/power_supply').iterdir())
    except OSError:
        battery = False
    machine = 'Laptop/portable (detected)' if portable or battery else ('Desktop (DMI reported)' if chassis in {'3', '4', '5', '6', '7', '15', '16'} else 'Unknown')
    nvidia = any('nvidia' in line.lower() or '[10de:' in line.lower() for line in gpus)
    nvidia_smi = command('nvidia-smi', '--query-gpu=driver_version', '--format=csv,noheader') if nvidia else None
    pacman_exists = bool(shutil.which('pacman'))
    pacman_db = command('pacman', '-Qq', timeout=10) if pacman_exists else None
    network_status = 'Not checked'
    if network:
        if shutil.which('curl'):
            network_status = 'GitHub reachable' if command('curl', '-fsSI', '--connect-timeout', '2', '--max-time', '4', 'https://github.com', timeout=5) is not None else 'GitHub check failed (network, DNS, proxy or policy)'
        else:
            network_status = 'Unknown (curl not installed)'
    # BlackArch is named in os-release by its own ISO (`ID=blackarch`), and by a
    # repository stanza when it is layered on a normal Arch install. Both are read,
    # because a person who added the repositories has made the same machine.
    blackarch_stanza = 'blackarch' in read('/etc/pacman.conf').lower()
    return {
        'os': info.get('PRETTY_NAME', 'Unknown'), 'os_id': info.get('ID', 'unknown'),
        'official_arch': info.get('ID') == 'arch' and Path('/etc/arch-release').is_file(),
        'blackarch': (info.get('ID', '').lower() == 'blackarch' or blackarch_stanza
                      or Path(BLACKARCH_MIRRORLIST).is_file()),
        # The Fedora installer is a second, narrower path: it does not touch the
        # AUR. Its gate is `ID=fedora` plus dnf, and both are reported rather than
        # required, because this tool answers "what is this machine" and lets the
        # installer decide which half of the repository applies to it.
        'official_fedora': info.get('ID') == 'fedora',
        'distro_like': info.get('ID_LIKE', ''),
        'dnf': ('Available' if shutil.which('dnf') else 'Not found'),
        'architecture': platform.machine(), 'cpu': cpu_line, 'memory': memory,
        'home_free_bytes': disk_free, 'root_free_bytes': root_free, 'device': machine, 'graphics': gpus,
        'graphics_status': 'Detected' if gpus else ('No graphics controller found' if pci else 'Unknown (lspci missing or failed)'),
        'nvidia': nvidia, 'nvidia_driver': nvidia_smi or ('Not detected by nvidia-smi' if nvidia else 'Not applicable / unknown'),
        'nvidia_module_loaded': Path('/sys/module/nvidia').is_dir() if nvidia else False,
        'nvidia_packages': [p for p in ('nvidia', 'nvidia-open', 'nvidia-dkms', 'nvidia-open-dkms') if pacman_db and p in pacman_db.splitlines()] if nvidia else [],
        'display_session': os.environ.get('XDG_SESSION_TYPE', 'Unknown'),
        'desktop': os.environ.get('XDG_CURRENT_DESKTOP', 'Unknown'),
        'hyprland_command': shutil.which('Hyprland') or 'Not found',
        'pacman': ('Local package database readable' if pacman_db is not None else 'Missing or local database query failed'),
        'pacman_lock': Path('/var/lib/pacman/db.lck').exists(),
        'sudo': 'Available' if shutil.which('sudo') else 'Not found',
        'network': network_status,
    }


#: The two package sources the first privileged step fetches, named in the
#: warning rather than implied: `setup_chaotic_aur` receives a key from
#: keyserver.ubuntu.com and installs two packages by URL from cdn-mirror.chaotic.cx.
FIRST_STEP_NEEDS = ("keyserver.ubuntu.com", "cdn-mirror.chaotic.cx")

#: The families this repository has an installer for. A derivative is grouped with
#: the family it derives from -- EndeavourOS with Arch, Nobara with Fedora -- because
#: the package manager, not the name, decides which installer applies.
FAMILIES = ('arch', 'fedora', 'other')

#: The one derivative `install.sh` supports rather than warns about, and the reason is
#: mechanical rather than a preference: BlackArch *is* Arch Linux with extra
#: repositories. pacman, the package names, the AUR and the Arch gate all still apply,
#: so the only thing the installer needs to know is that the machine is expected.
SUPPORTED_DERIVATIVES = ('blackarch',)


def is_blackarch(report):
    """True when this machine carries the BlackArch repositories.

    Kept separate from family() because it changes which *message* a person gets, not
    which installer runs: everything about the install is the Arch path.
    """
    if report.get('blackarch'):
        return True
    return str(report.get('os_id', '')).lower() in SUPPORTED_DERIVATIVES


def family(report):
    """Which installer applies to this machine: `arch`, `fedora` or `other`.

    `ID` first, then `ID_LIKE`, then the collected fact. A derivative that declares
    `ID_LIKE=arch` is an Arch machine for this purpose: the Arch installer will try to
    run on it and must be told it is not supported, which is a different answer from
    "no installer here applies".
    """
    named = report.get('distro_family')
    if named in FAMILIES:
        return named
    os_id = str(report.get('os_id', '')).lower()
    like = str(report.get('distro_like', '')).lower()
    if os_id == 'arch' or os_id in SUPPORTED_DERIVATIVES or 'arch' in like.split():
        return 'arch'
    if os_id == 'fedora' or 'fedora' in like.split():
        return 'fedora'
    return 'other'


def findings(report, target='arch'):
    """(kind, text) for everything a report says an installer should act on.

    ``target`` is which installer is asking, because the two gates are different:
    the Arch path needs vanilla Arch and pacman, and the Fedora path needs Fedora
    and dnf. A single report cannot answer both, so the caller says who it is --
    and a Fedora machine asked on behalf of the Arch installer is told to use the
    other one rather than being called a broken Arch.

    ``kind`` is BLOCKER or WARN. The split is deliberately narrow: a blocker is a
    fact that makes the run certain to fail, and a warning is anything that needs
    a judgement this tool does not have the evidence to make.
    """
    out = []
    applies = family(report)
    if target == 'arch' and applies == 'fedora':
        out.append(('BLOCKER',
                    f"this is {report.get('os', 'Fedora')}, and the Arch installer installs "
                    "from the AUR and Arch's repositories; run fedora_install.sh instead"))
    elif target == 'fedora' and applies == 'arch':
        out.append(('BLOCKER',
                    f"this is {report.get('os', 'Arch Linux')}, and the Fedora installer "
                    "installs from dnf and COPR; run install.sh instead"))
    elif applies == 'other':
        out.append(('BLOCKER',
                    f"{report.get('os', 'this system')} is neither Arch Linux nor Fedora, "
                    "and there is no installer here for it"))
    # BlackArch is the one exception, and it is checked before the vanilla gate rather
    # than inside it: it is Arch plus repositories, so every array and the AUR still
    # apply. Every other derivative stays a blocker.
    if target == 'arch' and applies == 'arch' and not report.get('official_arch') \
            and not is_blackarch(report):
        out.append(('BLOCKER',
                    f"{report.get('os', 'this system')} is not verified as vanilla Arch Linux "
                    "(ID=arch plus /etc/arch-release); every package array this installer "
                    "reads and the AUR it builds from are Arch-only. BlackArch is the one "
                    "derivative this installer supports; for any other, packages, service "
                    "names and AUR builds are unverified, so it stops before changing anything"))
    if target == 'fedora' and applies == 'fedora' and report.get('dnf') == 'Not found':
        out.append(('BLOCKER',
                    "this is Fedora but dnf is not installed, so fedora_install.sh has no "
                    "package manager to plan against"))
    if report.get('pacman_lock'):
        out.append(('BLOCKER',
                    "/var/lib/pacman/db.lck exists, so another package transaction is "
                    "running or one ended badly; every pacman call in this run would fail "
                    "against it, and deleting the lock is not this tool's decision"))
    if target == 'arch' and applies == 'arch' and str(report.get('pacman', '')).startswith('Missing'):
        out.append(('BLOCKER',
                    "pacman is not installed, so there is no package manager for this "
                    "installer to plan against"))
    elif target == 'arch' and applies == 'arch' and 'failed' in str(report.get('pacman', '')).lower():
        out.append(('WARN',
                    "the local package database could not be read, so every plan "
                    "lib/packages.sh prints would be computed from nothing"))
    network = str(report.get('network', ''))
    if network.startswith('GitHub check failed'):
        out.append(('WARN',
                    "the outbound probe could not reach https://github.com, and the first "
                    "privileged step fetches a key from " + FIRST_STEP_NEEDS[0] + " and two "
                    "packages from " + FIRST_STEP_NEEDS[1] + "; a machine behind an "
                    "allowlist can fail this probe and still serve both"))
    elif network.startswith('Unknown'):
        out.append(('WARN',
                    "curl is not installed, so the outbound probe did not run and the "
                    "first privileged step's two sources were not reached for it"))
    if report.get('nvidia') and not report.get('nvidia_module_loaded'):
        out.append(('WARN',
                    "an NVIDIA controller is present and no nvidia kernel module is "
                    "loaded; this installer changes no driver, so the session needs one "
                    "before Hyprland will draw"))
    if report.get('sudo') == 'Not found':
        out.append(('WARN',
                    "sudo is not installed, and the installer drops privileges with "
                    "`sudo -u` for every file it writes as the session's own user"))
    if report.get('hyprland_command') == 'Not found':
        out.append(('WARN',
                    "Hyprland is not on PATH yet, which is expected before the core "
                    "packages install and worth knowing if this is a second run"))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--json', action='store_true', help='Output machine-readable JSON')
    parser.add_argument('--no-network', action='store_true', help='Skip the outbound connectivity check')
    parser.add_argument('--require-arch', action='store_true', help='Exit nonzero unless this is vanilla Arch Linux')
    parser.add_argument('--target', choices=('arch', 'fedora'), default='arch',
                        help='Which installer is asking, so the gate is that installer\'s '
                             '(default: arch)')
    parser.add_argument('--blockers', action='store_true',
                        help='Print one BLOCKER or WARN line per finding and exit 1 on a blocker')
    parser.add_argument('--from-report', metavar='PATH',
                        help='Read a JSON report already written instead of collecting one')
    args = parser.parse_args(argv)
    if args.from_report:
        try:
            report = json.loads(Path(args.from_report).read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            print(f'preflight: could not read {args.from_report}: {exc}', file=sys.stderr)
            return 2
    else:
        report = collect(network=not args.no_network)
    if args.blockers:
        found = findings(report, args.target)
        for kind, text in found:
            print(f'{kind}: {text}')
        if not found:
            print('BLOCKER: none, and no warning either')
        blocked = any(kind == 'BLOCKER' for kind, _ in found)
        if args.json:
            print(json.dumps({'report': report,
                              'findings': [{'kind': k, 'text': x} for k, x in found],
                              'blocked': blocked}, indent=2))
        return 1 if blocked else 0
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print('Hardware & compatibility (read-only)')
        for label, key in [('OS', 'os'), ('Architecture', 'architecture'), ('CPU', 'cpu'), ('RAM', 'memory'),
                           ('Device type', 'device'), ('Display session', 'display_session'), ('Desktop', 'desktop'),
                           ('Hyprland', 'hyprland_command'), ('Pacman', 'pacman'), ('dnf', 'dnf'),
                           ('Sudo', 'sudo'), ('Network', 'network')]:
            print(f'  {label}: {report[key]}')
        free = report['home_free_bytes']
        print('  Home free space:', f'{free / (1024 ** 3):.1f} GiB' if free is not None else 'Unknown')
        root_free = report['root_free_bytes']
        print('  Root free space:', f'{root_free / (1024 ** 3):.1f} GiB' if root_free is not None else 'Unknown')
        print('  Graphics:', report['graphics_status'])
        for gpu in report['graphics']:
            print('    ' + gpu)
        if report['nvidia']:
            print('  NVIDIA driver:', report['nvidia_driver'])
            print('  NVIDIA kernel module:', 'loaded' if report['nvidia_module_loaded'] else 'not detected')
            print('  NVIDIA driver packages:', ', '.join(report['nvidia_packages']) or 'not detected (or pacman unavailable)')
            print('  NVIDIA: verify the driver and Hyprland guidance manually; no driver will be changed.')
        if report['pacman_lock']:
            print('  Warning: pacman lock exists; check for active package operations. Do not delete it automatically.')
        if is_blackarch(report):
            print('  BlackArch: supported, as the Arch path with extra repositories. '
                  'Hyprland, quickshell and the AUR are the same package manager and the same names.')
        if family(report) == 'fedora':
            print('  Fedora: use fedora_install.sh; the Arch installer and the AUR do not apply here.')
        elif not report['official_arch'] and not is_blackarch(report):
            print('  Warning: this is not verified as vanilla Arch Linux. Derivatives are not '
                  'supported, except BlackArch.')
    # --require-arch asks a narrower question than the installer's gate: "is this the
    # Arch Linux this repository is tested on". BlackArch is inside that answer now,
    # because the answer is about the package manager, not the distribution's name.
    return 1 if args.require_arch and not (report['official_arch'] or is_blackarch(report)) else 0


if __name__ == '__main__':
    sys.exit(main())
