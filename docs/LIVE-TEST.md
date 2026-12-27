# Testing iArch by Safari on a real machine

A followable path from a bare Arch install to "I have looked at this and it works".
Nothing here is a suggestion to skip: each numbered step prints something you can
read, and the next step assumes the one before it passed.

This page is new, and it exists because the repository could be installed but not
*checked* — the pieces to check it were all here (a preflight report, a health
check, a doctor, a theme validator) and none of them answered "is this install
here and working". Step 5 is that answer, in one command.

> **What is still unproven.** Every claim that needs a screen, a speaker or a
> compositor is listed with an id in [`UNVERIFIED.md`](UNVERIFIED.md). The six
> Dynamic themes are `partial` for exactly that reason: they validate, render and
> apply, and nobody has compared one against its reference screenshot. Step 7 is
> how you close that gap for one theme, and it takes an evening.

---

## 0. Before you touch the disk

You need a machine you can reinstall, a wired or stable connection, and about
40 minutes. The installers change system packages, repositories, services and the
login manager; this is not a rescue tool.

```bash
timedatectl status          # the clock must be right, or signature checks fail
ip -brief address           # you have an address
ping -c1 archlinux.org      # name resolution works
```

---

## 1. A base Arch install with the Hyprland profile

Boot the Arch ISO, run `archinstall`, and choose:

* **Profile → Desktop → Hyprland.** Keep **NetworkManager** as the backend.
* **Greeter:** `sddm` is fine. `install.sh` replaces it with the greetd greeter and
  writes down what was there before, so it can tell you how to go back.
* **User:** an ordinary user in `wheel`, not root. `install.sh` refuses a root
  session's user as the session's user, and a session owned by root is a session
  whose configuration nobody can edit.

Then reboot into the new system, as your user, and install git:

```bash
sudo pacman -S --needed git
```

The Wi-Fi steps that `archinstall` needs before it can start are in
[`../InstallNotes.md`](../InstallNotes.md#-arch-iso-wi-fi-setup-before-archinstall).

### 1b. Or a BlackArch machine

BlackArch is Arch with its own repositories on top, so the same page applies with
three differences:

* **Nothing to change about the base.** Any install of the BlackArch ISO is fine;
  you do not need to remove its repositories, tools or window managers, and the
  installer does not touch `/etc/pacman.conf`.
* **`yay` is the package path.** Step 2 of the wizard (`yay (package path)`) sees
  `ID=blackarch` and hands the repositories to `yay`, installing it from the AUR
  first if the machine has none. It should print `✓ done` and the note
  `repositories and AUR names both go through yay`. On a plain Arch machine the
  same step prints `– skipped` unless you passed `--yay`.
* **The report says so.** `./install.sh --preflight-only` prints
  `BlackArch: supported, as the Arch path with extra repositories` and no
  `BLOCKER:` line. If you see a blocker instead, the report did not recognise the
  machine — attach `~/.local/state/iarch/preflight.json` to an issue, because that
  file is the whole diagnosis.

A first BlackArch run is exactly the test `INS-10` in [`UNVERIFIED.md`](UNVERIFIED.md)
is waiting for, and the yay path itself is `INS-11`.

---

## 2. Clone, and ask whether this machine can run it

```bash
git clone https://github.com/darksafari6/iarch-by-safari.git
cd iarch-by-safari
./install.sh --preflight-only
```

`--preflight-only` needs no root and changes nothing. It is the same read-only
report the installer's first step reads, printed as prose. Read the two free-space
numbers and any `WARN:` line.

If it prints a `BLOCKER:` line, stop: the common ones are a distribution that is
not Arch, Fedora or BlackArch, a running package transaction holding
`/var/lib/pacman/db.lck`, and no `pacman` at all.

---

### 1c. The wizard, on a real terminal

This is the one thing no test in this repository can do, because every screen is
driven against a fake window (`INS-12`, `INS-13`). It takes two minutes and no
root:

```bash
cd iarch-by-safari
python3 install_ui.py --report ~/.local/state/iarch/preflight.json --plan /tmp/check-plan.json
```

Run it once in an **80x24** terminal and once in a large one, and once over a
serial console or with `LANG=C TERM=dumb` if you have a way to. What to look for:

* the six check rows are on the first screen, and `q` leaves the screen as it
  found it (no leftover box drawing, the cursor back where it was);
* arrow keys move the `>`; space ticks and unticks a box; `l` opens the log on the
  progress screen and closes it again;
* nothing wraps or is cut off at 80 columns, and in the plain terminal the marks
  are `OK`/`!`/`X` rather than `✓`/`✗`;
* the Summary screen names the chosen iArch sessions and themes and clearly states
  that third-party applications and optional package bundles are not selected;
* Bluetooth is shown only when preflight detects a Bluetooth adapter;
* `/tmp/check-plan.json` exists afterwards and `python3 -m json.tool` reads it.

Then the same wizard through the installer's own entry point, which is what
`INS-13` is about:

```bash
./install.sh --preflight-only     # read the checks first; no root, nothing changes
sudo ./install.sh                 # the wizard opens inside step 1, then 30 steps run
```

Step 1 prints the same six rows, then opens the wizard. Apply one screen, press
Enter on Install, and the rest of the run should install exactly what the Summary
said: `Preset: Recommended` is the same set the old default installed, and
`Preset: Custom` with nothing ticked installs the session and no extras. The plan
survives the run at `~/.local/state/iarch/install-plan.json`; the installer says
so at the end.

If the wizard refuses to open at all, `--plain` gets you the old questionnaire:

```bash
sudo ./install.sh --plain
```

---

## 3. The install itself

From a normal terminal, as your user:

```bash
./install.sh
```

**It does not need to be told to use sudo.** The first line says it is re-running
itself as root and does it; `SUDO_USER` is kept, so the install still belongs to
your account and not to root. `./install.sh --preflight-only` runs entirely as
you and needs no privilege.

The first thing it does is check the machine, before it asks anything: six rows
(system, package manager, live session, graphics, network, free space) with a
`problem` row stopping the run and naming the command that answers the question
without root. On an Arch-based derivative — EndeavourOS, Manjaro, CachyOS,
BlackArch — it prints the warning and asks once, or takes `--allow-derivative`.
On live media it offers continue / preflight only / cancel, and *cancel is what
Enter does*: a run on an ISO only continues when you say so.

Then the wizard (or `--plain`, or `sudo ./install.sh --yes`, or
`sudo ./install.sh --answers FILE`). `--yes` takes the default each prompt
advertises and is *not* "answer yes to everything" — the prompt that removes
packages keeps its `no`.

It then runs **30 numbered steps**. Each prints `✓ done`, `– skipped: <reason>` or
`✗ failed: <reason>`, and the last two lines of a finished run are the manifest
path and the command to check the machine with.

Two steps matter for the themes:

| Step | What it does |
| --- | --- |
| yay (package path) | Decides who installs packages: `yay` when you passed `--yay` or the machine is BlackArch, `pacman` otherwise. A failure here is a `✗`, and the run continues on pacman |
| Wallpapers | Copies the 4K art into `~/Pictures/Wallpapers/iArch by Safari` so a picker can find it |
| Dynamic theme packs | Validates all six packs **on this machine**, reads every sound as a WAV and confirms 48 kHz/16-bit/mono, then prints the two commands that pick one |

If the "Dynamic theme packs" step fails, the checkout cannot run its own themes and
the message says which file. Nothing after it depends on it — Classic still starts
the machine — so a failure there is a `✗` in the summary, not a dead install.

**A run on an up-to-date machine installs nothing.** Every package step asks
`pacman -Qu` which targets are actually out of date and passes `--needed`.

---

## 4. Log in

Reboot when it asks. On the login screen choose **iArch by Safari**. If you get a
black screen instead, switch to a TTY (`Ctrl+Alt+F2`) and read
[Troubleshooting in the README](../README.md#troubleshooting) — the first row is
the display manager.

---

## 5. Check that it worked

Open a terminal and run, **as your user, without sudo**:

```bash
./scripts/iarch-check.sh
```

Every line is `ok`, `warn` or `fail`:

* `ok` — found, and looks right.
* `warn` — missing, but the session can start. The line names the command that
  installs it.
* `fail` — the session this checkout describes cannot start as installed.

A healthy machine on a fresh install reads roughly:

```
31 ok, 3 warnings, 0 failures
The essentials are present. A warning is a missing extra, not a broken install.
```

The three warnings are usually the optional tools (`brightnessctl`, `slurp`,
`swaync`) and they say so. **Anything under `pack/…` or `sounds/…` that is not
`ok`** means the checkout is incomplete — re-clone it rather than editing files.

Add `--json` and the same findings come out as JSON, which is the right thing to
paste into a bug report: it contains no paths from your home directory beyond the
config root it already prints.

---

## 6. The six themes

```bash
iarch-theme list
iarch-theme current
iarch-theme preview ember --out /tmp/ember.png    # a deterministic PNG of the palette
iarch-theme apply gold-noir                      # applies, verifies, plays the switch sound
iarch-theme rollback                             # puts back exactly what was there
```

`iarch-theme list` marks all six `partial`. That word is not modesty and not a bug:
it means the pack validates, renders and applies, and nobody has compared it
against the PDF's screenshot on a running session. Step 7 is how that changes.

If `apply` fails it prints the failed surface and puts every file it had already
touched back, byte for byte. `iarch-theme recover <transaction-id>` is what to run
if the machine lost power in the middle of one; the journal id is printed by the
apply that was interrupted.

---

## 7. Close one `partial` — the one test only you can do

Pick one theme. Open its checklist:

```bash
less docs/themes/gold-noir.md
```

It has 25 rows, every Result cell reading `not yet compared`, because a Result cell
is a measurement, not a plan. Go down the rows on the running session — bar
silhouette, block order, workspace indicator, clock placement, gauges, battery,
overview variant, tiles, search pill, launcher, right sidebar, active toggle,
urgent notification, calendar and to-do, **left sidebar**, media dock, toast,
fonts, borders, wallpaper, motion, terminal, sound — and mark each one
`matches`, or `differs: <what>`.

The left sidebar row is the one this build has never had before. Two of the six
themes ask for a panel rather than a row list: Gold Noir gets the **media** panel
(picture picker over `~/Pictures`, quote card) and Mauve Eclipse gets the
**assistant**. The assistant says `Not configured` until a local model answers:

```bash
# optional, and only if you want the assistant to work
curl -fsSL https://ollama.com/install.sh | sh
ollama serve &            # listens on 127.0.0.1:11434
ollama pull llama3
./scripts/iarch-check.sh  # the panels/quotes row now says what it found
```

The panel refuses any address that is not loopback, so this is the only model it
can talk to: there is no setting that points it at a hosted API.

Sounds: the three cues play through `paplay`. `iarch-theme apply` plays the switch
sound, so if you hear nothing, the reason is audio, not the pack — check
`wpctl status` first.

**When every row is marked, and only then**, change that theme's status from
`partial` to `shipped` in `data/design/themes.json` and run:

```bash
python3 iarch/cli/gen_theme_status.py     # regenerates docs/themes/STATUS.md
python3 -m unittest tests.test_dynamic_packs
```

A theme promoted without its checklist filled in is a claim this repository's own
test suite will keep repeating.

---

## 8. What to send if something is wrong

```bash
./scripts/iarch-check.sh --json > /tmp/iarch-check.json
tools/preflight.py --json > /tmp/preflight.json
```

Both are read-only. Attach them, plus the failing step's `✗` line from the install
run. `iarch-check --json` names the check, the status, one sentence about what was
found, and the command that fixes it — which is usually the whole answer.

---

## Known gaps on a real machine

These are open in [`UNVERIFIED.md`](UNVERIFIED.md) and are not things a fresh
install will fix:

* **The on-screen keyboard** — `surfaces/osk/` is a README. Nothing draws keys.
* **A Themes page in Settings** — the six themes are applied from the command
  line, not from a window.
* **Per-theme cursor** — every preset ships the same Bibata theme, so a switch
  would be a claim rather than a change.
* **122 items in the register** — every one is a claim waiting on a session, a speaker
  or a compositor. Each row says what it blocks. `PANEL-01`, `PANEL-02` and `VA-11` are
  the three this page's steps 5 and 7 would close first.

Copyright (C) 2026 Safari — GPL-3.0-or-later
