# Decisions

Every decision that changes the shape of this project is written here once, with
the alternatives it rejected and what it costs. A decision is not a plan: the
schedule lives in [ROADMAP.md](ROADMAP.md) and
`docs/THEMES-MILESTONES.md`, and the claims that are still
unproven live in [UNVERIFIED.md](UNVERIFIED.md).

Ids are `D-<part>-<number>`. `D-T1-*` are the decisions of the dynamic-themes
part 1; the plan that produced them is [PART-PLAN-T1.md](PART-PLAN-T1.md).

---

## D-T1-01 — two shell engines, exactly one running at a time

**Context.** The session's bar, launcher, control center, notifications, wallpaper
and lock behaviour are all one upstream shell process, started by the `noctalia`
line of `.config/hypr/startup.lua` (recorded in `data/design/startup.json`,
`exec_once`). The dynamic-themes work needs a shell whose every colour, radius,
font and duration comes from a theme pack at runtime.

**Decision.** This project ships a second QML engine of its own — engine id
`dynamic`, name "iArch Shell" — beside the existing one, engine id `classic`, name
"Classic". Exactly one of the two may run: `iarch-shell-switch` stops one before it
starts the other, and `iarch-doctor shell` reports a violation rather than guessing
which one won. `classic` remains the default engine, and remains what the installer
configures, until `dynamic` passes the QA gate of milestone M5.

**Rejected.**
- *Fork or patch the existing shell.* Its release is pinned at v5.4.1 and every key
  this project writes is verified against that pin (`data/design/noctalia.json`);
  a fork would make each of those citations a claim about code this project has to
  keep correct itself, forever.
- *Both at once, one hidden.* Two layer-shell surfaces, two notification servers and
  two lock clients on one compositor is a session whose behaviour depends on which
  process answered a bus name first. That is not a state a person can diagnose.
- *Replace Classic immediately.* Every shortcut, mode switch, doctor probe and
  installer step in this repository is verified against the pinned release. Making
  the new engine the default before it has passed the same QA would break work that
  is proven today.

**Costs.** Two engines to keep working, one switch command that has to be
trustworthy, and a QA gate that has to be honest about which engine it ran on.

## D-T1-02 — the second engine is built on Quickshell

**Context.** A shell needs layer-shell surfaces, a notification server, compositor
IPC, audio and media state, and a lock client.

**Decision.** Build "iArch Shell" on Quickshell. Read out of its own source tree
(`quickshell-mirror/quickshell`, `master`, tag `v0.3.2`, LGPL-3.0):

- configurations are discovered as `<xdg config dir>/quickshell/<name>/shell.qml`,
  run with `quickshell --config <name>`, with `--daemonize`, and with
  `--no-duplicate` to refuse a second instance of the same configuration
  (`src/launch/parsecommand.cpp`);
- `quickshell list --json`, `quickshell kill` and `quickshell log` give an outside
  process a way to see and stop an instance (`src/launch/parsecommand.cpp`);
- `quickshell ipc call <target> <function> [args…]` reaches an `IpcHandler` in QML
  (`src/launch/parsecommand.cpp`, `src/io/ipchandler.hpp`), which is how a theme
  apply asks a running shell to hot-swap;
- `PanelWindow` (`src/window/panelinterface.hpp`), `NotificationServer`
  (`src/services/notifications/qml.hpp`), the `Hyprland` singleton including
  `usingLua` and `dispatch()` (`src/wayland/hyprland/ipc/qml.hpp`), and PipeWire,
  MPRIS, UPower, polkit and status-notifier services are its own modules;
- its crash handler will not restart a shell that crashed within 10 seconds of
  launch (`src/launch/main.cpp`), which is the same window this project uses to
  decide a start failed.

**Rejected.**
- *Write a shell on raw Wayland protocols.* Layer shell, session lock, a
  notification daemon and compositor IPC would all become this project's code to
  verify and maintain.
- *A GTK or web shell.* Neither gives layer-shell panels with per-monitor
  exclusivity, and both would leave the glass look this repository's tokens define
  as an approximation.
- *Extend the existing shell's own configuration surface.* Its verified key set
  (`data/design/noctalia.json`, including what it deliberately withholds) does not
  expose per-surface geometry, motion or shape tokens; that is the gap the whole
  dynamic-themes plan exists to close.

**Costs.** A new runtime dependency (package availability on Arch and Fedora is
`ENG-01`), Qt ≥ 6.6 with private headers, and an LGPL-3.0 component this project
uses unmodified through its own QML — recorded in
`docs/THEMES-ASSETS.md` and, when the installer depends on it, in
`branding/notices.json`.

## D-T1-03 — `engine: "ishell"` in a pack, `dynamic` at runtime

**Context.** The pack format names the renderer a pack targets; the switch command
and the state records name the running engine. Two vocabularies for one idea is a
bug waiting to be typed.

**Decision.** The pack field keeps the value the format specifies, `"ishell"`. The
runtime engine id is `dynamic`. Exactly one table — `PACK_ENGINE_TO_ENGINE` in
`iarch/cli/theme_engine.py` — maps between them, and a test asserts the map is
total over both catalogues. Nothing else in the repository is allowed to translate
between the two words.

**Rejected.** *Rename one to match the other.* The pack value is part of a
published format version, and the runtime id is what a state file, a doctor report
and a settings toggle say; either rename would put a migration in front of a
format that has not shipped yet.

## D-T1-04 — dynamic packs are directories, Classic packs stay flat

**Decision.** A dynamic pack is `data/themes/<id>/` containing `theme.json`,
`palette.json`, `layout.json`, `motion.json`, `sounds.json`, `hypr.json`,
`apps.json`, plus `wallpapers/` and `preview/`. The six Classic packs keep their
existing flat `data/themes/<id>.json` files and their existing
`data/themes/schema.json` unchanged, so `iarch-theme apply greenhouse`, the
installer render and every current test keep working byte for byte.

**Rejected.**
- *One flat file per dynamic pack.* A pack carries a palette, geometry, motion,
  sound and per-application sections; one file would be several thousand lines and
  impossible to review one section at a time, which is how the six packs will be
  built in Part 5.
- *Convert the Classic six to directories now.* Nothing gains from it in this part,
  and it would touch six validated files, two installers and a dozen tests for a
  format the Classic renderer does not read.

## D-T1-05 — one committed reference pack

**Context.** CI validates `data/` twice over: rule 3 fails a document no schema
covers, rule 4 fails a schema no document uses (`.github/workflows/iarch-checks.yml`,
step "Validate every JSON file in data/ against its schema", and the same rules in
`tests/test_data_files.py`). Seven new pack schemas with no committed pack would
fail rule 4 on the first run.

**Decision.** Ship `data/themes/dynamic-reference/`: the smallest complete pack,
used by the schema tests as the known-good input and by the validator tests as the
base they mutate. It is recorded in `data/design/themes.json` with
`status: "reference"`, and `iarch-theme list` and `apply` never offer it.

**Rejected.** *A test fixture outside `data/`.* It would keep CI green by leaving
the schemas unexercised by the step that exists to exercise them.

## D-T1-06 — seven schemas, closed, palette-only colours, token-only sizes

**Decision.** `data/schemas/theme-pack.schema.json` for the manifest and one schema
per remaining file (`theme-pack-palette`, `-layout`, `-motion`, `-sounds`, `-hypr`,
`-apps`), all draft-07, all with `additionalProperties: false`, all requiring
`_copyright` like every other document in `data/`. A pack file may not carry a
colour literal: colours are `palette.json` roles referenced by name, and the
validator rejects a `#` literal anywhere else. Sizes are named tokens from
`layout.json`'s scale, never bare numbers in a component.

**Rejected.** *One schema for the whole pack.* A pack is reviewed and edited one
file at a time; one schema would make every error message point at the pack instead
of the file, and `schema_version` would have to change for a motion-only edit.

## D-T1-07 — export is a capped `tar.gz`, import refuses everything hostile

**Decision.** `iarch-theme export <id> <file>` writes a gzip-compressed tar of the
pack directory, and refuses to produce one larger than 2 MB. `iarch-theme import
<file>` refuses an archive over 2 MB compressed or 8 MB unpacked, a member with an
absolute path, a `..` component, a symlink or hard link, an executable mode bit, a
file the pack format does not name, or a pack that fails validation — and it
imports into a new directory, never over an existing pack, without `--force`.

**Rejected.** *A zip file.* `tar.gz` needs no dependency beyond the standard
library, and its member metadata (mode, type, link target) is exactly what the
refusals above have to read.

## D-T1-08 — the apply pipeline is the animation pipeline, generalised

**Decision.** A dynamic apply runs: validate the pack → snapshot every file it will
touch → render each surface → write the active record → signal the running shell
over IPC → `hyprctl reload` → read `hyprctl configerrors` and count only lines that
were not there before → on any failure restore the snapshot, reload again, and
report what was refused and why → on success play the switch sound. The compositor
half lives in `iarch/lib/compositor.py` behind an injectable runner so the whole
pipeline is testable with fakes.

`iarch/cli/iarch_anim.py` keeps its own verified copy of the same sequence in this
part: it is 924 lines of tested code whose citations and rollback wording are
asserted by `tests/test_iarch_anim.py`, and moving it under a theme-format change
would put proven behaviour at risk for no gain in this part.

**Rejected.** *Write-then-hope with a warning.* The repository rule is that a
pipeline rolls back to the previous working state and tells the user; a half-applied
theme is a desktop nobody can describe.

## D-T1-09 — the active record gains `engine` and `overrides`, with a migration

**Decision.** `~/.config/iarch/theme.json` is `{schema_version, id, engine,
overrides}`; a bare `{"id": …}` — the shape every existing install has — is read as
`schema_version: 1`, `engine: "classic"`, no overrides, and is rewritten in the new
shape the first time anything writes it. Per-token user overrides live in
`~/.config/iarch/theme-overrides.json` under `data/schemas/theme-overrides.schema.json`,
so an override can be validated, exported and thrown away without touching the
selection. The repository ships the empty-but-valid default as
`data/theme-overrides.default.json`, the way it ships
`data/settings.default.json`, which is also what keeps the schema exercised by the
`data/` validation step in CI.

**Rejected.** *A new file for the new fields.* Two records that both claim to say
which theme is active is a drift this project would have to test for forever.

## D-T1-10 — `data/design/themes.json` is the catalogue of record

**Decision.** Both groups are listed in `data/design/themes.json` with, per pack:
`id`, `name`, `group`, `engine`, `status` (`shipped`, `planned`, `reference`),
`source_screenshot` where one exists, and `verified_against`/`source` for the record
itself as every other design record carries. `docs/themes/STATUS.md` is generated
from it by `iarch/cli/gen_theme_status.py`, which offers `--check` and is run in CI,
and a test fails when the generated document and the record disagree.

**Rejected.** *Hand-write the status document.* A hand-written status page is a
second catalogue, and the two drift in the direction that matters: the page says a
theme is done.

## D-T1-11 — `iarch/shell/` ships as a skeleton with the rules already enforced

**Decision.** This part creates the layout and the rules, not the shell:
`shell.qml` under 150 lines, `runtime/` pure QtQuick (no `Quickshell` import, so
`qmllint` and an offscreen test can read it), `services/` the only place a
`Quickshell.*` import is allowed below the entry point, `components/` and
`surfaces/` empty but README'd for Parts 2–4, and `tests/` holding a QtTest file
that runs where `qmltestrunner` exists. `tests/test_shell_layout.py` enforces the
folder set, the README sections, the line budgets, the header comments, the import
rule and the no-hex-colour rule in this part, so Part 2 inherits a shape it cannot
silently break.

**Rejected.** *Wait until Part 2 to create the folders.* The layout is what the
pack format's `layout.json` and `motion.json` sections are written against; deciding
it after the packs exist means rewriting packs.

## D-T1-12 — `iarch-sounds` is scheduled, not stubbed

**Decision.** `assets/sounds/` and its README ship in this part, because the six
Classic packs already name `assets/sounds/<id>/notify.ogg` and the folder's absence
is what makes the renderer warn. The `iarch-sounds` command itself is scheduled at
M4 (Part 6), where the sounds are synthesized; this part documents that and does not
ship an empty command that reports success.

**Rejected.** *A stub CLI.* A command that exists and does nothing is worse than a
documented schedule: it reads as shipped.

## D-T1-13 — Refuse recovery when the other shell cannot be proved stopped

**Decision.** A process-table failure is not an empty process table. The switch
refuses before taking action if either engine cannot be searched; after stopping
an engine it checks again before launching another. Manual rollback checks the
previous engine's preflight first, then stops and rechecks the other engine before
starting the previous one. Automatic recovery also refuses to restart while the
attempted target still runs or its state is unknown. The report identifies an
incomplete recovery instead of claiming success.

**Limit.** This is not a session-wide mutex: unrelated processes can appear after
the check, and D-Bus ownership can change independently. Live verification and
a safe notification handoff are still required before enabling Dynamic.

## D-T1-14 — Scope toolkit process identification to the iArch configuration

**Decision.** A toolkit binary may run unrelated configurations. A process-name
match alone is not permission to stop every matching PID. When such processes
exist, identify the iArch configuration through its scoped JSON instance list,
intersect its PIDs with the process table, and refuse on ambiguous or inconsistent
results. Pinned toolkit source `src/launch/command.cpp` at
`9b0f339b19057f4731bf3b48293307d7ef241671` emits `pid` in nonempty JSON and a
`No running instances for ...` message for an empty list. This behavior is
UNTESTED-LIVE; scope and PID checks do not eliminate process-identity races.

## D-T1-15 — Guard notification preflight and serialize Dynamic transactions

**Decision.** Before a real or planned switch, reject an unknown notification
owner or one that does not belong to the current engine. A malformed successful
D-Bus reply is unknown, not an unowned name. Serialize Dynamic apply and rollback
using one private advisory state lock, rejecting a symlink lock path.

**Limit.** The bus probe is a point-in-time check, not a bus-name reservation;
other clients can take the name after it runs. The advisory lock covers cooperating Classic and Dynamic writers, not external
editors or independent daemons. Live behavior remains unverified and is not
grounds to enable the experimental session shell.

## D-T1-16 — Shared lock and explicit Dynamic opt-in

**Decision.** Cooperating Classic/Dynamic apply commands, Dynamic rollback and
shell switch use the same private `shell-switch.lock`; nesting within one thread
is supported, and foreign symlinks or hard-linked lock files are refused. The
Dynamic engine also requires an explicit boolean `dynamic_engine_enabled` in
`~/.config/iarch/dynamic-engine.json`; missing, malformed or symlinked records
mean false. This flag does not override the separate unfinished-shell guard.

**Limit.** This is advisory and does not constrain independent programs, direct
editing, or entry points that have not been integrated. Both public programmatic and CLI switch/rollback entry points use the
verified handoff/recovery primitive. Bus behavior remains
UNTESTED-LIVE, and notification history is not transferred.

## D-T1-18 — Refuse new session mutations while recovery is pending

Classic and Dynamic theme entry points and shell switching check the handoff and
transaction journals under the shared lock before mutating. Unreadable or
unfinished records fail closed; dry runs and handoff recovery remain available.
The Dynamic apply entry point requires explicit opt-in as well as the switcher;
Dynamic rollback is not disabled when the opt-in is removed. This prevents a
new cooperating operation from obscuring an interrupted one, but is not a
a lock on independent editors or daemons. Bus and compositor behavior remains
UNTESTED-LIVE.

## D-T1-17 — Journal Dynamic apply before the first write

Dynamic apply snapshots its output and rollback checkpoint into the shared
transaction journal and checks output fingerprints before compensating; it
refuses to overwrite subsequent edits. It requires a sole Dynamic shell owning
notifications before apply and before publishing the new selection. Recovery
is exposed as `iarch-theme recover ID`, restores the prior snapshot, asks the
compositor to reload, compares errors, and verifies the prior owner. Cross-engine handoff, Classic apply, and explicit Dynamic rollback participate in
recoverable journals; incomplete recovery remains open and must be retried. The feature flag and
unfinished-shell guard stay in force; all live behavior is UNTESTED-LIVE.

## D-T1-19 — Coordinated cross-engine recovery

The transaction runner journals each handoff and theme step under the session
lock, compensates in reverse, and restores the previous engine record. Classic
presets stage in a temporary home before their journalled writes; Dynamic never
writes Classic shell configuration. For legacy glass presets in a Hyprland session, verify ownership and reload
inside the transaction and compensate on failure. Offline legacy invocations
retain their historical best-effort post-commit reload; `--no-reload` skips it. Non-cooperating
processes are outside the advisory lock; live behavior is UNTESTED-LIVE.

## D-T1-20 — Install the experimental shell without enabling it

Arch Extra lists `quickshell` 0.3.2-1 (package page checked 2026-11-09).
The installer attempts a nonfatal toolkit install and links the repository config
without replacing an existing user config; it never opts in or starts the engine.
Settings offers an explicit preference with a shared-lock, atomic, backed-up write.
The separate skeleton guard remains mandatory, and the opt-in alone never switches
the running session. Fedora packaging and live installation/UI behavior are
UNTESTED-LIVE.

## D-T1-21 — Welcome card and guarded theme selection

Settings Home offers a welcome card with the same explicit, default-off preference
as Appearance; the installed-theme selector delegates to `iarch-theme apply`,
never starts shell processes directly, and excludes planned packs. The existing
v5 session has no first-login tour; adding a Home card does not claim one exists.
The installer also attempts Arch Extra validation and preview dependencies. GTK
interaction, toolkit installation and the complete session remain UNTESTED-LIVE.

## D-T1-21 — First-run welcome card and live Classic reload

The first Settings launch opens Home until the user completes its welcome card;
completion is durable and does not enable or start the experimental engine. It
does not automatically launch Settings at login. In a Hyprland session the legacy
glass projection verifies ownership and compositor/shell reload before journal
commit; offline invocations retain their compatibility behavior. Live GUI, bus
and compositor behavior is UNTESTED-LIVE.

## D-T2-01 — Demand-driven adapters and bounded helper requests

The core's placeholder consumers activate brightness and Bluetooth only for the
right sidebar, compositor data for the overview, and spectrum for the dock;
media stays active while either the dock or right sidebar is visible. Network,
statistics and theme validation requests time out and ignore a response after
the timeout. Deferred failed-start checks avoid treating a normal exit as a
failure before its exit signal. These are local fakes and lint checks, not proof
of live Quickshell or process signal ordering; see ENG-29.

## D-T2-02 — The shell is tested in a real QML engine, offscreen

Every shell test before this decision either read QML as text or evaluated a pure
JS helper with Node. Both are worth keeping and neither can catch a wrong property,
an assignment to a read-only one, an unresolvable type or a value that crosses
from Python into QML with the wrong runtime shape — which is what actually stops a
shell from starting. So a real engine is now part of the suite:
`tests/test_shell_qml_engine.py` creates a headless `QGuiApplication` (PySide6,
`QT_QPA_PLATFORM=offscreen`), builds all 56 gallery instances, feeds the theme
runtime a bundle from the real CLI helper, and runs the harnesses in `tests/qml/`.

It found four defects on its first run (a read-only `implicitWidth`, a harness
calling a method the delegate never had, a projection bundle refused because a
JSON `[]` arrives as a non-array, and three qmllint findings). The decision is to
keep this as a **permanent** layer, not a one-off investigation, because each of
those is invisible to a text assertion.

Where Qt genuinely is not available the module skips with the reason its probe
returned, never silently: a skip that looks like a pass is what made the old
report unreadable. The engine is configured through two environment variables
(`IARCH_QML_PYTHONPATH`, `IARCH_QML_SHIM_DIR`) so a CI image with a normal system
Qt needs neither.

What it does not do: render a frame. Shaders, blur, masks, fonts as glyphs and
layer-shell geometry stay UNTESTED-LIVE, and `SurfaceWindow.qml` cannot be
constructed at all because `WlrLayershell` is an attached object that no pure-QML
double can supply. The guard stays for exactly that reason.

## D-T2-03 — The performance budget is split into two measurements

Task 7 asks for idle CPU under 3 percent and under 250 MB resident at balanced
quality. Neither can be measured without a session, and the old state of affairs was
that nothing was measured and the numbers lived only in prose. They are now split:

- `iarch-shell perf` samples a **running** shell, and reports `unavailable` when
  there is none. It never reports a zero that reads as compliance.
- `iarch-shell perf --library` measures the half no session is needed for: the fixed
  cost of loading the component library, in fresh processes (QML caches compiles on
  disk, so a second load in one process measures the cache). Held to 400 ms and
  120 MB — a fraction of the session limit, so a loaded tree still leaves room for a
  frame.

Measured here: 56 instances, ~68 ms, 77 MB. That is a **floor** for the session
budget, and the JSON output says so in as many words rather than reusing the number.
A test lowers the budget to zero and asserts the same measurement then fails, so the
comparison is known to be live rather than decorative.

## D-T3-04 — The lock screen is hyprlock, generated from the pack

Part 3 asks for a lock surface in Quickshell: blurred wallpaper, large clock, date,
avatar or initials, a password field that shakes on error, an optional media line,
a notification count, multi-monitor, and PAM through the Quickshell API "as
allowed (verify)". **The shipped lock screen is hyprlock**, generated from the
active theme pack by `iarch/cli/render_hyprlock.py`, and that is the fallback the
part asked to be documented rather than a quiet substitution.

**Why not the Quickshell surface.** Three reasons, in order of weight:

1. **A lock screen that does not appear is worse than one with fewer features.**
   `WlSessionLock` is the one surface where a wrong assumption is unrecoverable:
   the session is either locked or it is not, and there is no debug console behind
   it. This repository already records that it cannot build `SurfaceWindow.qml`
   offscreen at all (`WlrLayershell` is an attached object no QML double can
   supply — `tests/test_shell_qml_engine.py`, M1 not met). A lock surface is
   therefore the one surface that would ship with no test beyond a syntax check.
2. **PAM through the Quickshell API is unverified here.** hyprlock's PAM path is
   documented and already in use: `data/design/hyprlock.json` records
   `auth:pam:enabled` and the module default, and nothing in this project ever
   holds a credential. A second PAM path in a second process, written from a
   manual rather than from a session, is a security surface with no evidence.
3. **The fallback is not a downgrade.** hyprlock has the blurred capture, the
   clock, the field, `fail_text` and the input-field fail colour, and it is the
   same binary the session already installs. What it does not have is per-widget
   blur (a frosted card has to be a semi-transparent shape) and a shake animation
   (its animation tree is `fade` and `inputField*` only, recorded in
   `data/design/hyprlock.json`, so a "shake" is the field's fail colour and
   `fail_text`, not a motion).

**What was added to the renderer for this part** — the parts of the brief that
hyprlock *can* do:

- **The date.** hyprlock substitutes `$TIME` and `$TIME12` but has no `$DATE`, so
  the date is the one widget whose text is a command:
  `cmd[update:60000] date '+%A %-d %B'`. A command that never exits hangs
  hyprlock's `AsyncResourceGatherer`, so `date` is deliberate — it terminates. This
  is the only `cmd[]` in the file, and a test counts them.
- **Avatar or initials.** `iarch/lib/lock_identity.py` looks for an image under the
  home directory, refuses a path that resolves outside it, and refuses an extension
  hyprlock's record does not list (a `.gif` renders as nothing). With no image the
  initials are drawn as a label, so no image widget points at a file that is not
  there; with an image the clock moves down instead of overlapping it.

**Never.** No password is logged, stored, hashed or written by anything in this
part. hyprlock authenticates through PAM; the generator emits `auth:pam:enabled`
and stops. `lock_identity` never sees a credential.

**Cost.** The media line and the notification count are not on the lock screen:
hyprlock has no MPRIS or notification widget, and `data/design/hyprlock.json`'s
`not_in_hyprlock` records that shape of gap. They stay on the bar and the media
dock, which is where a person looks while the session is unlocked.

## D-T3-01 — The shell surfaces are pure views, the adapters are thin

Every surface in `iarch/shell/surfaces/` is plain QtQuick that takes its data as
properties and reports intent as signals. It imports no Quickshell module, reads
no file, starts no process, and contains no colour literal. The Quickshell types
— `Process`, `WlrLayershell`, `Pipewire`, PAM — live in `iarch/shell/services/`
and in one adapter per surface.

**Why.** The surfaces are the part with behaviour worth testing, and a file that
imports `Quickshell.Io` cannot be built by an engine that is not Quickshell's.
The bar, the overview and the launcher are each exercised offscreen in the real
QML engine on every run; the layer-shell wiring around them is not, and
`docs/UNVERIFIED.md` says so. The alternative — one file per surface that does
everything — would have made the surfaces untestable in exchange for saving a
call-through.

**Cost.** A call-through per action, and a property per piece of data. Worth it:
the overview's window actions are asserted as an ordered sequence against a
recording fake, which is only possible because the surface does not hold the pipe.

## D-T3-02 — Window actions are focus-then-act, because v0.57.2 has no targeted dispatcher

The overview's context menu offers Close, Dump to workspace and Swap with
workspace on a window that is usually not focused. The obvious spelling is the
`hyprctl` one: `dispatch closewindow address:0x55d…`. **It is not used here.**

The repository pins Hyprland v0.57.2 with a Lua config, and its dispatcher tree
(`data/design/keybinds.json`, read from `LuaBindingsDispatchers.cpp`) has no
address parameter on any window dispatcher: `hl.dsp.window.close`, `.kill`,
`.move` and `.swap` all act on the *focused* window. The `address:0x…` form in the
`dispatch` command belongs to a config provider this build does not use, so
emitting it would have compiled, read correctly, and closed the wrong window.

**So** `surfaces/overview/window_actions.js` returns ordered steps, and closing an
unfocused window is `["focus", "close"]`. A person right-clicking a tile has
looked at that tile; a dispatcher acting on whatever was focused before would do
something else entirely.

**Verified by** `tests/qml/OverviewFakeHarness.qml`, a fake compositor that records
every call, plus a deliberate break of the order that the suite shows produces
`close, close` instead of `focus, close`.

## D-T3-03 — The launcher's modes are decided in Python, not in QML

The launcher answers six kinds of question from one text box: applications,
arithmetic, unit conversion, emoji, clipboard history, web search and `>` system
verbs. The router that decides which is `iarch/lib/launcher_modes.py`, reached
through the existing `shell_launcher.py` JSON helper; the QML surface only
displays `{mode, argument, label}` and asks the helper for the mode's data.

**Why.** Two of the modes are security-relevant. The calculator must never
evaluate — it goes through `launcher_math`, which parses with `ast` — and the `>`
prefix must only accept verbs that exist, or it becomes a way to run anything.
Both are properties a Python test can assert directly. A router in QML would be a
second implementation, free to disagree with the first, and the view would be the
one deciding whether a string reaches a dispatcher.

**Cost.** A process round-trip per keystroke, already debounced by
`LauncherService`. When the helper is not up the view still opens and says "Type
to search": `classify()` checks for the function before calling it, which a test
pins because an unguarded call threw from a binding.

## D-T3-05 — The session menu is the confirmation, and no session action sits on a key

Part 3 asks for a power menu wired to `Super+X`, `Super+L` and `Super+Shift+E`
through shell IPC, with a confirmation in front of the destructive actions. Three
of those four facts were already true of this repository and one was not.

**Already bound, through shell IPC, before this part:** `Super+Shift+E` opens the
session panel (`session.exit-menu` → `panel-toggle session`); `Super+L` sends
`session lock`; `Super+Shift+P` opens the control centre's power context. The
`data/design/noctalia-ipc.json` `session` verb carries all five actions as its
`choices`, so nothing needed inventing.

**What was not true:** `Super+X` was free of a session bind, and the obvious reading
of the task — bind logout, reboot and shutdown to keys — is refused by this
repository's own checker. `iarch/cli/iarch_keybinds.py`'s `confirmation_rule` treats
a session-ending action on a key as an error: *"bind the menu instead, which noctalia
already draws"*. Lock and suspend are the two exceptions it names, because both can
be undone by logging back in or waking the machine.

**So the key opens the menu, not an action**, and the confirmation lives in the
menu. `surfaces/power/power_actions.js` cannot return a runnable destructive action
on the first press — the result of a first press on "Restart" carries `armed` and a
question and no `run` key at all, and the suite asserts that for every action in the
closed set. The second press must name the armed action and arrive inside six
seconds.

**The key itself: `Super+X` was already taken.** `mouse.resize-2` — resize mode — is
`Super+X` for `mouse:273`, and the compositor resolves key names case-insensitively,
so a second `Super+X` is two handlers on one combination. Every remaining `Super`
letter is bound and `Super+Ctrl+B/C/D/K/M/O/R/S` are reserved with reasons. The
menu is therefore reachable at `Super+Shift+E` and `Super+Shift+P`, which were
already bound, and **no new letter was taken**. Recording that plainly is better
than taking a key away from a documented reservation or quietly shipping a conflict
the checker would refuse.

**Cost.** The menu is not on `Super+X`, which is where a reader of the brief expects
it. Fixing that means moving resize mode off that combination first, which changes
how a mouse drag starts for every existing user of this map; that is a decision for
the part that owns the key map, not a side effect of adding a menu.

## D-T3-06 — Layer rules are generated per surface, and the names come from the tree

Part 3 asks for layer rules for every shell namespace, generated from the active
pack, with the syntax verified for the installed Hyprland version and recorded
here. All four of those are one decision each.

**The shape was already verified, so it is reused rather than re-derived.**
`iarch/cli/gen_glass_lua.py` has emitted `hl.layer_rule` calls since the glass work,
and its shape — a name, `match = { namespace = ... }`, then effects — is what
`data/design/tokens.json`'s `hyprland.layer_rule_effects` records as the vocabulary
Hyprland v0.57.2 honours: `blur`, `blur_popups`, `ignore_alpha`, `no_anim`,
`dim_around`, `xray`, `animation`, `order`, `above_lock`, `no_screen_share`. A new
generator, `iarch/cli/gen_layer_rules_lua.py`, emits the same shape for the shell's
own namespaces instead of Noctalia's.

**The namespace names are read out of `SurfaceHost.qml`.** A hard-coded list stops
matching the shell the day somebody adds a surface. The shell builds its namespace as
`ishell-<surfaceName>` in `SurfaceWindow.qml:29`, and every surface is instantiated
in `SurfaceHost.qml`, so both halves of the name are in the tree. The generator
finds six today — `bar`, `dock`, `overview`, `sidebar-left`, `sidebar-right`, `osk` —
and `--report` names any surface the pack has no rule for. A test asserts the
reference pack covers all six, so a seventh surface fails the suite rather than
shipping unfrosted.

**The pack gained a `layer_rules` array, and it is optional.** `hypr.json` is
`additionalProperties: false`, so the schema had to be extended and the reference
pack updated in the same commit or `dynamic-reference` would have failed to
validate. `layer_rules` is deliberately **not** in `required`: a pack written before
this part stays valid and simply leaves Hyprland's own layer behaviour in place,
which is the honest meaning of "this pack says nothing about frost".

**Two validations, because Hyprland only warns.** The pack schema refuses an effect
outside the recorded vocabulary, and the generator refuses it again against
`tokens.hyprland.layer_rule_effects` before it emits a line. Hyprland ignores an
unknown layer-rule effect with a warning nobody reads, so a typo would otherwise
ship a rule that does nothing and look correct in the file.

**The output is a tracked payload, not a runtime file.**
`.config/hypr/generated/layer-rules.lua` is committed, like `glass.lua` and
`animations.lua`, and `test_part3_acceptance.py` records it against the reference
pack that justifies it. That was a reversal: it first went in beside
`generated/theme.lua`, which is the one generated file that is *not* tracked, and
the `--check` gate added to CI then failed on a fresh checkout because the file it
was asked to compare did not exist. The deciding difference is that the theme is
written from `~/.config/iarch/theme.json` — the user's own choice, which no commit
can know — while these rules come from a pack in this repository. A committed file
can be compared to a fresh render; a per-user one cannot. `hyprland.lua` still loads
it with `loadfile`, so a session without it keeps the default frost rather than
failing to start.

**Cost.** A pack that names a surface the shell does not create gets a rule for
nothing, which is harmless and unnoticed. The opposite case — a surface with no
rule — is the one that matters, and it is the one `--report` and the suite check.

## D-2026-12-DIAG: the diagnostics overlay is not a registry surface

Context: `iarch/shell/runtime/registry.js` validates exactly six themed surfaces
(bar, overview, both sidebars, dock, osk), each with the same five keys, and every
`data/themes/*/layout.json` carries all six. The in-session overlay for `iarch-anim` and
`iarch-doctor` is not one of those things: no theme configures it, nobody toggles it from
a bar, and it must not survive as an enabled surface that `iarch.surface toggle` could
reopen.

Decision: it is a transient window, created by `ShellCore` only while a report is on
screen and destroyed when it is dismissed, reached through its own IPC target
`iarch.diagnostics` (`motion`, `shell`, `dismiss`, `status`). The rules
(`surfaces/diagnostics/diagnostics_report.js`) and the drawing
(`PureDiagnosticsOverlay.qml`) are pure and tested offscreen; the process
(`services/Diagnostics.qml`) is a thin adapter; the window is UNTESTED-LIVE like every
other layer-shell surface.

Consequence: adding a seventh themed surface later still means touching the registry and
every layout; this overlay does not, and cannot be enabled by accident.

## D-T7-01: the shortcut overlay is the second transient window, for a different reason

Context: Part 7 reserved `Super+H` for "every shortcut, searchable, in glass". The
terminal half shipped first — `iarch-cheatsheet` is a real overlay you can filter — and
the glass half is `surfaces/shortcuts`. It has the same registry question as
[D-2026-12-DIAG](#d-2026-12-diag-the-diagnostics-overlay-is-not-a-registry-surface) and
a different answer to "why".

Decision: it is a transient window as well — created by `ShellCore` while
`services/Shortcuts.qml` holds `open`, destroyed when it closes, reached through
`iarch.shortcuts` (`show`, `hide`, `toggle`, `reload`, `status`) — and it reads its rows
from the **terminal overlay's own `--json` answer**, not from the keybind record. The
surface is one step further from the window than the diagnostics one: the adapter runs
the command, `shortcut_rows.js` decides every row and sentence, and the QML draws.

Why not a registry surface: the reason is the diagnostics reason, not a theme one. A
seventh themed surface would have to appear in `runtime/registry.js` with the five keys
and in every `data/themes/*/layout.json`, and it would then be an enabled surface that
`iarch.surface toggle` could reopen without a map to show. The overlay is a page you
read, not a panel a theme styles.

Why it takes the whole output: the diagnostics overlay is a strip because a report is a
glance. A cheatsheet is a page you type into, so this one is a full layer with
`keyboardFocus: Exclusive` — the only surface in this shell that asks for the keyboard.

Consequence: two transient windows now exist, and the rule that makes them safe is the
same one the diagnostics overlay set: whatever can create one can destroy it, and neither
is reachable from the registry. `tests/test_shell_components.py` asserts that both are
gated on their adapter's own state and that neither polls.

## Premium Customization PDF — Part 1

- The PDF requests a new shared look, but this repository already has theme packs, session tokens, GTK tokens, and Part UI's theme-studio export under `settings.json`. The first Part 1 record is therefore a schema-backed integration contract, not a competing runtime writer. Until each adapter is implemented and tested against its owning application, existing records remain authoritative; Part 1 must not silently rewrite them.
- App-specific config targets and reload commands are not guessed. They require official-version verification and fixture tests before manifests can apply them. The safe template and marker primitives may be developed independently.
- The PDF's Part 1 CLI requirement says ten-minute undo, while the global customization rule says ten seconds. Part 1's explicit CLI requirement governs that CLI; UI-driven apply remains ten seconds unless a later part clarifies otherwise.
