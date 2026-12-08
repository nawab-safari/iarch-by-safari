# Surfaces

Every visual surface of the shell, what it is for, where its rules live, and what
has actually been observed working. The architectural rule behind all of them is
[D-T3-01](DECISIONS.md): a surface is **plain QtQuick** that takes its data as
properties and reports intent as signals. It imports no Quickshell module, reads no
file, starts no process, and contains no colour literal. The Quickshell types live in
`iarch/shell/services/`.

That is not tidiness. It is the difference between a surface that can be built
offscreen by the QML engine on every test run and one that can only be checked by
reading it.

| Surface | Directory | Tests | State |
| --- | --- | --- | --- |
| [Bar](#bar) | `surfaces/bar` | 23 | built, UNTESTED-LIVE |
| [Overview](#overview) | `surfaces/overview` | 26 | built, UNTESTED-LIVE |
| [Launcher](#launcher) | `surfaces/launcher` | 46 | built, UNTESTED-LIVE |
| [Media dock](#media-dock) | `surfaces/media` | 24 | built, UNTESTED-LIVE |
| [OSD](#osd) | `surfaces/osd` | 30 | built, UNTESTED-LIVE |
| [Session menu](#session-menu) | `surfaces/power` | 20 | built, UNTESTED-LIVE |
| [Notification centre](#notification-centre) | `surfaces/notifications` | 38 | built, UNTESTED-LIVE |
| [Control centre](#control-centre) | `surfaces/control` | 26 | built, UNTESTED-LIVE |
| [Dock](#dock) | `surfaces/dock` | 26 | built, UNTESTED-LIVE |
| [Sidebars](#sidebars) | `surfaces/sidebar` | 27 + 44 | built, UNTESTED-LIVE |
| [Diagnostics overlay](#diagnostics-overlay) | `surfaces/diagnostics` | 60 | built, UNTESTED-LIVE |
| [Shortcut overlay](#shortcut-overlay) | `surfaces/shortcuts` | 39 | built, UNTESTED-LIVE |
| [Lock screen](#lock-screen) | `iarch/cli/render_hyprlock.py` | 92 | generated, UNTESTED-LIVE |

385 tests across the twelve QML surfaces, plus 92 for the lock screen and its identity
handling.

---

## Bar

`PureBar.qml` is the only file an adapter needs. The pack's `layout.json` names one
of five variants — `hex`, `pills`, `center`, `wide-stats`, `wide-bell` — and an
unknown value falls back to `wide-bell`. Thirteen toggleable blocks are laid out five
ways by one `BarBlocks.qml`; a variant is a layout decision, not a second bar.

`geometry.js` holds the arithmetic: which blocks float, how wide a centred bar may
grow (at most a third of the screen), where the margins go. Workspace indicator styles
are `dots`, `bubbles`, `pill-group`.

Namespace: `ishell-bar`.

## Overview

Opens on `Super+Tab`, closes on `Esc`. Ten tiles in a 5×2 grid, windows drawn as
proportionally scaled rectangles inside them (uniform scale, so a window keeps its
shape), the focused workspace outlined in the accent. Click a tile to switch, click a
window to focus, drag a window onto another tile to move it, middle-click to close,
right-click for a menu.

The menu is the part with consequences, so it resolves to **ordered steps** rather
than command strings: closing a window that is not focused is `["focus", "close"]`,
because Hyprland v0.57.2 has no address-targeted window dispatcher
([D-T3-02](DECISIONS.md)). Dump-to-workspace and swap-with-workspace open a
`Workspace 1…10` chooser, and the chosen number is re-validated before it reaches the
compositor.

Variants: `grid-bordered`, `grid-plain`.

## Launcher

One text box answering seven kinds of question, routed in Python
([D-T3-03](DECISIONS.md)):

| Typed | Mode | Enter does |
| --- | --- | --- |
| `fire` | application search, fuzzy then by launch frequency | launches |
| `2+2` | calculator — parsed with `ast`, never evaluated | copies |
| `5 km to mi` | unit conversion, same parser | copies |
| `:fire` | emoji from a local table | copies |
| `;`, `;git` | clipboard history via cliphist | restores byte-for-byte |
| `?hyprland` | web search, only with an https engine template configured | opens |
| `> lock` | a verb from the **closed** list the adapter passes in | runs |

`>` accepts only verbs in that list: an unknown word is a search that finds nothing,
never a run. Variants: `centered`, `top-pill`.

## Media dock

Cover art with an accent glow, title and artist, a previous/play/next pill, the
centred readout the pack specifies (`00:55 / 03:13`), the spectrum drawn full width
behind the controls, and side chips. Slides up when playback starts and hides after
eight idle seconds.

Three rules live in `media_format.js` because they are arithmetic: a stream with no
length shows its position alone (not `00:55 / --:--`); a seek past the end is
**refused rather than clamped**, because clamping reports success for a seek that did
not happen; and hours are never suppressed, which a `allowHours` flag once did —
a 75-minute track printed as `1:15:00 / 15:00`.

The compact `services/MediaCard.qml` is reused, not reimplemented.

## OSD

Seven kinds share one surface: volume, microphone, brightness, caps lock, keyboard
layout, the colour picker's result, and the screenshot confirmation. One surface
because five Timers each hiding themselves drift out of step the first time two
popups are asked for in the same second.

- A **gauge appears only where a fraction means something**; an empty ring beside
  "Caps Lock on" reads as zero volume.
- **Caps lock is truth, not a fraction.** Passing `true` through a clamp made "on"
  render as "off".
- A **sticky message does not restart its clock**, or an OSD that says "off" stays up
  for as long as the key is pressed.

The colour picker is an argument list: `hyprpicker -n -f <format>`. `-n` always,
because coloured output would put escape codes into the helper's JSON; `-z` never,
because it disables the lens the pack asks for.

## Session menu

Lock, suspend, log out, restart, shut down. The destructive three take **two
presses**: a first press returns `{armed, confirmation}` with no `run` key at all, and
the second must name the armed action and arrive within six seconds
([D-T3-05](DECISIONS.md)).

The menu exists because `iarch/cli/iarch_keybinds.py` refuses to put a session-ending
action on a key. `Super+Shift+E` and `Super+Shift+P` open it through shell IPC.

## Notification centre

`PureNotificationCentre.qml` draws one list three ways — `toasts`, `history`, `grouped` —
and every rule behind it lives in `notification_centre.js` so the engine can check it.
`services/Notifications.qml` owns the server and the clock; `services/SurfaceContent.qml`
draws the pane through this surface rather than through the inline list it replaced.

Three rules, and the first is the one that loses notifications when it is wrong:

- **`expireTimeout: -1` means never; `0` means the server did not say.** The spec's own
  values. Collapsing them costs an application every notification it deliberately holds
  open, and an urgent one (`urgency: 2`) never expires either.
- **A hovered card is excluded inside `expired()`, not by cancelling a timer.** A timer
  belongs to the adapter, two cards can expire in one tick, and a rule that runs after
  the fact cannot put back what a timer already withdrew.
- **A dismiss reports an id and does nothing else.** `afterDismiss()` answers the
  survivors *and* the index that went, so the view can animate a move rather than a
  rebuild — three cards jumping at once is the flicker this file exists to prevent.

## Control centre

`PureControlCentre.qml` draws a grid of service tiles beside the notification list.
Every decision is in `control_centre.js`: which tiles exist, what each says, what
pressing one does, and the closed list of verbs.

**A service has three states and the third is the point.** Available, unavailable, and
*unknown* — available but unable to report. `Unknown` and `Off` are different words
because they mean opposite things; a Wi-Fi card with no driver is not a card that is
switched off. This is Part 4's acceptance rule reaching the shell.

**A tile carries a verb, never a command.** `"toggle-wifi"`, not an argument list — the
launcher's `>` prefix rule again. A verb outside the adapter's allowlist cannot be
pressed, and no allowlist at all means every tile is drawn disabled rather than as
buttons that do nothing.

## Dock

`PureDock.qml` draws the pinned applications with a run indicator, sized from
`dock_geometry.js`. The dock namespace existed since Part 3 while the directory held a
README.

**Sized before it is laid out.** The width comes from the same arithmetic that places the
icons, because the dock must know its width before it can be centred — a `Row` measures
after it lays out, so a dock built from one runs off the edge of a narrow display and
looks like a rendering bug.

**Fewer icons, not smaller ones.** Shrinking an icon to fit is a dock nobody can read.
**A press in the gap is a press on nothing** — the dock hit-tests its own clicks rather
than giving each icon a `MouseArea`. **"Open" never draws as "closed"**: a running
application with no window count still gets one dot.

## Sidebars

`PureSidebar.qml` with `side: "left" | "right"` — the day on the left
(`today, tasks, timer, stopwatch`) and the machine on the right
(`battery, network, audio, media, system, display, bluetooth`). One surface for both,
because they differ only in which rows they show.

**The left side has three panels, not one.** The pack names `day` (the four rows
above), `media` or `assistant`; `PureLeftPanel.qml` draws the last two from text
`left_panels.js` decides. The media panel is a card (cover, title, `1:16 / 3:44`, a
seek bar that asks the media adapter for a second), a picture picker over one
folder, and a rotating quote card. The assistant panel shows its provider, says
`sending to <provider>` while a request is out, and says `Not configured` with the
address to start a local model on when there is none. Its data comes from
`iarch/cli/shell_local_panels.py` through `services/LeftPanel.qml`: a read-only
folder scan that counts what it refused, a quote file that may be absent, and one
prompt to a **loopback-only** model. Every string on screen is decided in the JS and
tested through Node; the panel itself has never been drawn on a session
(`THEM-05`, `PANEL-01`, `PANEL-02`).

**A missing measurement is not a zero.** A CPU percentage with no second sample is
`Unavailable`, not `0%`. A muted output says `Muted`, not `0%`. `Unknown`, `Off` and
`Unavailable` are three different words for three different situations. A row whose
service is missing still appears — a row that vanishes is a row a person looks for and
cannot find.

## Lock screen

hyprlock, generated from the active pack by `iarch/cli/render_hyprlock.py`
([D-T3-04](DECISIONS.md)): blurred capture, frosted card, password field, large clock,
the date, and an avatar or initials. `iarch/lib/lock_identity.py` finds the avatar,
refuses a path that resolves outside the home directory, and refuses an extension
hyprlock's record does not list.

The date is the one widget whose text is a **command** — `cmd[update:60000] date …` —
because hyprlock substitutes `$TIME` but has no `$DATE`. It terminates, which is the
property that matters: a command that never exits hangs the resource gatherer.

**Nothing in this part logs, stores or hashes a password.** Authentication is PAM,
through hyprlock, and the generator emits `auth:pam:enabled` and stops.

Not on the lock screen: the media line and the notification count. hyprlock has no
MPRIS or notification widget, and `data/design/hyprlock.json` records that gap.

---

## Shortcut overlay

`Super+H` opens the keyboard map as a window: a search box, every bind grouped by
category, the held ones last, Escape to close. It is the glass half of what
Part 7 built in a terminal — `iarch-cheatsheet` still works from a shell and is still
the fallback — and it draws the **terminal overlay's own `--json` answer** rather than
reading the keybind record again, so the two cannot disagree about what a key does.

`shortcut_rows.js` decides every row, group and sentence: 129 rows become 15 groups and
a one-line summary, an empty result becomes a sentence rather than an empty pane, and a
reserved-but-unbound key is drawn as *not bound* in words. The rule it exists for is
that **a single character is a key, not a search word** — `t` means the T key, so it
matches three binds rather than every row whose description happens to contain a `t`,
which would be the one reply a cheat sheet must never give. `tests/test_shell_shortcuts_surface.py`
runs that rule against the real payload in Node and drives eleven states of the surface
through the QML engine offscreen.

Two things it is deliberately not: a registry surface (no theme configures it, and an
enabled surface `iarch.surface toggle` could reopen without a map is worse than none —
[D-T7-01](DECISIONS.md)), and a shortcut runner (activating a row closes the overlay;
the bind is already in the compositor's map and this shell does not press keys for you).

Namespace: `ishell-shortcuts`. It is the one surface that asks for the keyboard, because
it has a box you type into.

## Diagnostics overlay

`iarch-anim` and `iarch-doctor` answer questions that only mean something next to a live
session: did the preset I just chose reach the disk, did the compositor accept it, is a
second shell engine still running, is some other daemon holding the notification bus.
Both tools answer to a terminal. `PureDiagnosticsOverlay.qml` puts the answer on screen
for the twelve seconds it is worth reading and then withdraws itself.

`diagnostics_report.js` decides every row and every state, so the surface can be tested
without an engine: six rows for a motion answer, six for a shell answer, and a summary
that reports the worst of them. The rows were checked against the real `--json` payloads
of both commands, not against the documentation.

The rule it is built on is the one Part 4 set and this part has now met three times:
**a check that did not run is not a check that passed.** `iarch-anim` prints
`"verdict": "not-run"` when there is no `luac` to check with; `iarch-doctor` prints
`"searched": false` with a reason when `dbus-send` is absent. Those are the two most
common answers on a fresh machine, and drawing either as a tick would be the exact lie
the fields exist to prevent. So an absent or unrecognised answer is `unknown` with the
tool's own reason in the row, and `unknown` outranks `ok` in the summary.

Two things it is deliberately not:

* **Not a registry surface.** The themed registry is six surfaces with five keys each,
  agreed by `runtime/registry.js` and every `data/themes/*/layout.json`. This is not
  themed, nobody toggles it from a bar, and a seventh slot left `enabled` could be
  reopened by `iarch.surface toggle` long after its answer was stale. It is a transient
  window over its own IPC target (D-2026-12-DIAG).
* **Not a poll.** `services/Diagnostics.qml` holds one `Process` and starts it only when
  someone asks through `iarch.diagnostics`; nothing is measured at rest.

`services/Diagnostics.qml` also records that a non-zero exit is a finding, not a crash:
`iarch-doctor shell --json` exits 1 when it has something to report, so the answer is
parsed whenever stdout holds JSON and the exit code only supplies the wording.

---

## What "UNTESTED-LIVE" means here

Every surface above builds, and its rules are asserted, in a real QML engine running
offscreen. None of them has been drawn on a running session on this machine: there is
no compositor, no PipeWire, no MPRIS player, no cava and no hyprpicker here. So the
tests prove the arithmetic, the state machines and the wiring; they do not prove that
a bar looks right, that a drag moves a window, or that a frost renders.

The parts that could not be built at all offscreen — anything needing
`WlrLayershell` — are the adapters in `services/`, and `docs/UNVERIFIED.md` carries
the specific gaps with the reason each one is still open.

## How a surface is tested

1. **Pure logic in JavaScript** (`geometry.js`, `window_actions.js`,
   `launcher_model.js`, `media_format.js`, `osd_state.js`, `power_actions.js`),
   exercised through Node from Python. This is where arithmetic and ordering live.
2. **A QML harness** in `tests/qml/`, which builds the surface offscreen against a
   fake adapter and asserts what it reports. `OverviewFakeHarness.qml` records every
   compositor call; `PowerHarness.qml` presses the buttons in the orders that matter.
3. **A negative control.** The overview's ordering test is paired with a deliberately
   broken version that produces `close, close`, so the passing assertion is known to
   be about something.
4. **Registration.** `tests/test_shell_qml_engine.py` asserts every harness in
   `tests/qml/` is either run by a named test module or in its documented exemptions.
   A harness nobody runs is a file, not a test.
