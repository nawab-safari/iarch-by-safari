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

#: The two facts that make a machine an Arch machine for this installer's purposes.
#: `arch_based` is deliberately about the package manager and the file it reads, not
#: about the distribution's name: EndeavourOS, Manjaro and CachyOS all install from
#: Arch's repositories with pacman, which is why the installer can run on them with a
#: warning and a confirmation instead of refusing them.
PACMAN_CONF = '/etc/pacman.conf'
ARCH_RELEASE = '/etc/arch-release'

#: The two repositories that are only ever both enabled on an Arch-family machine. Used
#: as the last of the three signals, for a machine whose os-release lost ID_LIKE.
BASE_REPOS = ('core', 'extra')

#: A live ISO's root filesystem is one of these, and `/run/archiso` is where archiso
#: puts its own state. Any of the three is enough to say "this is live media".
LIVE_ROOT_FILESYSTEMS = ('overlay', 'tmpfs')


def live_media():
    """(is_live, reasons) -- is this machine running from a live ISO, and how do we know.

    Three independent signals, because a live session is the one environment where an
    install silently evaporates at reboot: archiso's own directory, a root filesystem
    that is an overlay or a tmpfs, and the archiso kernel command line. One is enough;
    the reasons are returned so the installer can say which one it saw rather than
    asserting a fact about the machine.
    """
    reasons = []
    if Path('/run/archiso').is_dir():
        reasons.append('/run/archiso exists')
    for line in read('/proc/mounts').splitlines():
        fields = line.split()
        if len(fields) >= 3 and fields[1] == '/':
            if fields[2] in LIVE_ROOT_FILESYSTEMS:
                reasons.append(f'the root filesystem is {fields[2]}')
            break
    if 'archiso' in read('/proc/cmdline'):
        reasons.append('the kernel command line names archiso')
    return bool(reasons), reasons


def gpu_vendor(gpus):
    """Which of the three vendors this machine has, and whether that is ambiguous.

    The NVIDIA question the installer asks is only worth asking when the answer is not
    already on the PCI bus. ``mixed`` means more than one vendor is present (laptops
    with hybrid graphics, and desktops with an Intel iGPU), and ``unknown`` means lspci
    could not be read -- both are the cases where a person's answer is better than a
    guess from a device id.
    """
    seen = set()
    for line in gpus:
        lowered = line.lower()
        if 'nvidia' in lowered or '[10de:' in lowered:
            seen.add('nvidia')
        if 'amd' in lowered or 'ati' in lowered or '[1002:' in lowered:
            seen.add('amd')
        if 'intel' in lowered or '[8086:' in lowered:
            seen.add('intel')
    if not seen:
        return ('unknown' if not gpus else 'none'), len(seen) > 1
    if len(seen) > 1:
        return 'mixed', True
    return next(iter(seen)), False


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
    mirror_paths = ['/etc/pacman.d/mirrorlist', BLACKARCH_MIRRORLIST]
    active_mirrors = [line.strip() for mirror_path in mirror_paths
                      for line in read(mirror_path).splitlines()
                      if line.lstrip().startswith('Server =')]
    mirror_status = 'Configured' if active_mirrors else ('Not applicable' if not pacman_exists else 'No active Server entries')
    keyring_dir = Path('/etc/pacman.d/gnupg')
    keyring_status = ('Not applicable' if not pacman_exists else
                      'Initialized' if keyring_dir.is_dir() and
                      any((keyring_dir / name).exists() for name in ('pubring.gpg', 'pubring.kbx', 'trustdb.gpg'))
                      else 'Not initialized')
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
    pacman_conf = read(PACMAN_CONF)
    enabled_repos = [line.strip().strip('[]') for line in pacman_conf.splitlines()
                     if line.strip().startswith('[') and not line.strip().startswith('#')]
    arch_based = bool(pacman_exists and Path(PACMAN_CONF).is_file() and (
        info.get('ID', '').lower() == 'arch'
        or 'arch' in info.get('ID_LIKE', '').lower().split()
        or Path(ARCH_RELEASE).is_file()
        or all(repo in enabled_repos for repo in BASE_REPOS)))
    is_live, live_reasons = live_media()
    try:
        bluetooth_present = any(Path('/sys/class/bluetooth').iterdir())
    except OSError:
        bluetooth_present = False
    vendor, vendor_ambiguous = gpu_vendor(gpus)
    return {
        'os': info.get('PRETTY_NAME', 'Unknown'), 'os_id': info.get('ID', 'unknown'),
        'official_arch': info.get('ID') == 'arch' and Path('/etc/arch-release').is_file(),
        'blackarch': (info.get('ID', '').lower() == 'blackarch' or blackarch_stanza
                      or Path(BLACKARCH_MIRRORLIST).is_file()),
        # `arch_based` is what the Arch installer's derivative rule reads: pacman, its
        # configuration file, and any one of the three Arch-family signals.
        'arch_based': arch_based,
        'pacman_repos': enabled_repos,
        'live_media': is_live,
        'live_reasons': live_reasons,
        'bluetooth': bluetooth_present,
        'gpu_vendor': vendor,
        'gpu_vendor_ambiguous': vendor_ambiguous,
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
        'pacman_process_active': bool(command('pgrep', '-x', 'pacman') or command('pgrep', '-x', 'yay')),
        'keyring_status': keyring_status,
        'mirror_status': mirror_status,
        'terminal': 'Interactive' if sys.stdin.isatty() else 'Non-interactive',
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


def is_derivative_accepted(report):
    """True when this Arch-family machine is one the installer may run on.

    BlackArch is the one distribution this repository installs on as its own path;
    anything else that is Arch-based (pacman, /etc/pacman.conf and an Arch-family
    os-release, `/etc/arch-release`, or the core and extra repositories) reaches the
    same answer through `arch_based`. The distinction between the two is only in the
    message a person reads: one is expected, the other is warned about and confirmed.
    """
    return is_blackarch(report) or bool(report.get('arch_based'))


def derivative_name(report):
    """The word the installer shows for this machine: `blackarch`, `arch` or `derivative`."""
    if is_blackarch(report):
        return 'blackarch'
    if report.get('official_arch'):
        return 'arch'
    return 'derivative'


def status_table(report, target='arch'):
    """Six rows a person reads in five seconds: (label, state, detail).

    ``state`` is OK, WARNING or PROBLEM, and it is the same judgement `findings` makes --
    a PROBLEM row and a BLOCKER finding are always the same fact. This exists because
    the report as prose is a page and the question at the start of an install is one
    line per thing: is the system, the package manager, the live medium, the graphics,
    the network and the disk space going to be a problem. The installer prints this
    before it asks anything, and `--status` prints it on its own.
    """
    kinds = dict.fromkeys(('system', 'packages', 'live', 'graphics', 'network', 'space'), 'OK')
    detail = {key: '' for key in kinds}
    found = findings(report, target)

    name = report.get('os', 'this system')
    detail['system'] = name
    if any(kind == 'BLOCKER' and ('installer here for it' in text or 'neither Arch Linux' in text
                                  or 'is not verified as vanilla' in text
                                  or 'does not look like an Arch machine' in text
                                  or 'run fedora_install.sh' in text
                                  or 'run install.sh instead' in text)
           for kind, text in found):
        kinds['system'] = 'PROBLEM'
    elif derivative_name(report) == 'derivative':
        kinds['system'] = 'WARNING'
        detail['system'] = f"{name} (Arch-based derivative, unverified)"

    pacman = str(report.get('pacman', 'Unknown'))
    detail['packages'] = pacman
    if pacman.startswith('Missing pending') or pacman.startswith('Missing') or report.get('pacman_lock'):
        kinds['packages'] = 'PROBLEM'
        if report.get('pacman_lock'):
            detail['packages'] = f'{pacman}; /var/lib/pacman/db.lck is held'
    elif 'failed' in pacman.lower():
        kinds['packages'] = 'WARNING'

    if report.get('live_media'):
        kinds['live'] = 'WARNING'
        detail['live'] = 'running from live media: changes are lost at reboot'
    else:
        detail['live'] = 'installed system'

    graphics = report.get('graphics_status', 'Unknown')
    vendor = report.get('gpu_vendor', 'unknown')
    detail['graphics'] = f'{graphics}' + ('' if graphics.startswith('Unknown') else f' ({vendor})')
    if report.get('nvidia') and not report.get('nvidia_module_loaded'):
        kinds['graphics'] = 'WARNING'
        detail['graphics'] += '; NVIDIA controller with no kernel module loaded'
    elif graphics.startswith('Unknown'):
        kinds['graphics'] = 'WARNING'

    network = str(report.get('network', 'Unknown'))
    detail['network'] = network
    if network.startswith('GitHub check failed') or network.startswith('Unknown'):
        kinds['network'] = 'WARNING'

    free = report.get('root_free_bytes')
    if free is None:
        kinds['space'] = 'WARNING'
        detail['space'] = 'free space unknown'
    else:
        detail['space'] = f'{free / (1024 ** 3):.1f} GiB free on /'
        if free < 5 * 1024 ** 3:
            kinds['space'] = 'WARNING'
            detail['space'] += ' (less than 5 GiB)'

    labels = (('system', 'System'), ('packages', 'Package manager'), ('live', 'Live session'),
              ('graphics', 'Graphics'), ('network', 'Network'), ('space', 'Free space'))
    return [(label, kinds[key], detail[key]) for key, label in labels]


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
    # The last signal is the machine itself rather than its name: an Arch-based system
    # whose os-release lost ID_LIKE (or never had one) is still pacman, still core and
    # extra, still the Arch path. `arch_based` is collected from pacman, /etc/pacman.conf,
    # /etc/arch-release and the enabled repositories.
    if report.get('arch_based'):
        return 'arch'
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
    # A derivative is a machine this installer can run on with a warning, not a machine
    # it refuses: EndeavourOS, Manjaro, CachyOS and BlackArch all install from Arch's
    # repositories with pacman, so every package array and the AUR still resolve. What
    # is unverified is everything else -- service names, the greeter, a mirrorlist the
    # derivative replaced -- and that is what the warning says. The installer asks for a
    # confirmation, or takes --allow-derivative.
    #
    # `arch_based` is the fact, not the name: pacman, /etc/pacman.conf, and one of
    # os-release's ID/ID_LIKE, /etc/arch-release, or core and extra both enabled.
    if target == 'arch' and applies == 'arch' and not report.get('official_arch') \
            and not is_blackarch(report):
        named = report.get('os', 'this system')
        if report.get('arch_based'):
            out.append(('DERIVATIVE',
                        f"{named} is an Arch-based derivative, not vanilla Arch Linux. Its "
                        "packages come from the Arch repositories and the AUR, so the "
                        "installer can run here, but service names, the greeter and the "
                        "mirrorlist it replaced are unverified on this distribution"))
        else:
            out.append(('BLOCKER',
                        f"{named} is grouped with Arch Linux by its own os-release but does "
                        "not look like an Arch machine: pacman is not installed, "
                        f"{PACMAN_CONF} is missing, or none of ID=arch, /etc/arch-release "
                        "or the core and extra repositories is present. The installer reads "
                        "every package array and builds from the AUR, so it stops before "
                        "changing anything"))
    if target == 'fedora' and applies == 'fedora' and report.get('dnf') == 'Not found':
        out.append(('BLOCKER',
                    "this is Fedora but dnf is not installed, so fedora_install.sh has no "
                    "package manager to plan against"))
    if report.get('pacman_lock'):
        out.append(('BLOCKER',
                    "/var/lib/pacman/db.lck exists, so another package transaction is "
                    "running or one ended badly; every pacman call in this run would fail "
                    "against it, and deleting the lock is not this tool's decision"))
    if target == 'arch' and applies == 'arch' and report.get('keyring_status') == 'Not initialized':
        out.append(('WARN',
                    "the pacman keyring does not look initialized; after reviewing the system state, "
                    "initialize it with: sudo pacman-key --init && sudo pacman-key --populate archlinux"))
    if target == 'arch' and applies == 'arch' and report.get('mirror_status') == 'No active Server entries':
        out.append(('WARN',
                    "the pacman mirror configuration has no active Server entries; edit /etc/pacman.d/mirrorlist "
                    "or run your distribution's documented mirror refresh tool, then retry"))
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


#: The kinds a finding can have, narrowed by the caller's attitude to derivatives.
#: A DERIVATIVE finding is the one fact whose severity is a choice: the machine can run
#: this installer, and whether it does is the person's decision (or `--allow-derivative`).
BLOCKER, WARN, DERIVATIVE = 'BLOCKER', 'WARN', 'DERIVATIVE'


def effective(findings_list, allow_derivative=False):
    """The findings as the run will treat them, once the derivative decision is made.

    Without the allowance a derivative is a BLOCKER, so every existing caller that only
    understands BLOCKER and WARN keeps its old answer; with it, the same finding is a
    WARN that still says what is unverified.
    """
    if allow_derivative:
        return [(WARN if kind == DERIVATIVE else kind, text) for kind, text in findings_list]
    return [(BLOCKER if kind == DERIVATIVE else kind, text) for kind, text in findings_list]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--json', action='store_true', help='Output machine-readable JSON')
    parser.add_argument('--no-network', action='store_true', help='Skip the outbound connectivity check')
    parser.add_argument('--require-arch', action='store_true',
                        help='Exit nonzero unless this is vanilla Arch Linux (a derivative '
                             'is still a derivative)')
    parser.add_argument('--allow-derivative', action='store_true',
                        help='Treat an Arch-based derivative as a warning instead of a '
                             'blocker, the way install.sh --allow-derivative does')
    parser.add_argument('--status', action='store_true',
                        help='Print the six-row status table (system, package manager, live '
                             'session, graphics, network, free space) and exit 1 only on a '
                             'PROBLEM row')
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
    if args.status:
        rows = status_table(report, args.target)
        if args.json:
            print(json.dumps({'report': report,
                              'status': [{'row': label, 'state': state, 'detail': text}
                                         for label, state, text in rows]}, indent=2))
        else:
            print('Checks before anything changes (read-only)')
            for label, state, text in rows:
                print(f'  {label:<16} {state:<8} {text}')
        return 1 if any(state == 'PROBLEM' for _, state, _ in rows) else 0
    if args.blockers:
        found = effective(findings(report, args.target), args.allow_derivative)
        for kind, text in found:
            print(f'{kind}: {text}')
        if not found:
            print('BLOCKER: none, and no warning either')
        blocked = any(kind == BLOCKER for kind, _ in found)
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
        elif report.get('arch_based') and not report.get('official_arch'):
            print('  Derivative: this is Arch-based (pacman, ' + PACMAN_CONF + ' and an '
                  'Arch-family os-release), not vanilla Arch Linux.')
            print('              Packages come from the Arch repositories and the AUR; '
                  'service names,')
            print('              the greeter and the replaced mirrorlist are unverified here. '
                  'install.sh')
            print('              warns and asks, or takes --allow-derivative.')
        if report.get('live_media'):
            print('  Live session: ' + '; '.join(report.get('live_reasons', [])) + '.')
            print('              Everything installed now is lost at reboot, packages are '
                  'unpacked into RAM,')
            print('              and a Wayland session may not start while an X11 desktop '
                  'holds the GPU.')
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
