# Part 3 report — Shared Surfaces I

Bars, overview, launcher, media dock, OSD, lock screen and the session menu. Every
one of the six QML surfaces builds offscreen in a real QML engine and has its rules
asserted; the lock screen is generated from the pack and validated against its
record. **None of them has been drawn on a running session** — that is what
UNTESTED-LIVE means below, and it is the honest limit of this part.

| Task | State | Evidence |
| --- | --- | --- |
| 1. Five bar variants | Built | `surfaces/bar/` (7 files), 23 tests |
| 2. Workspace overview | Built | `surfaces/overview/` (4 files), 26 tests |
| 3. Launcher | Built | `surfaces/launcher/` + 3 lib modules, 46 tests |
| 4. Media dock and card | Built | `surfaces/media/` (2 files), 24 tests |
| 5. OSD and small popups | Built | `surfaces/osd/` + `capture_args.py`, 30 tests |
| 6. Lock screen and idle | Generated | `render_hyprlock.py`, `lock_identity.py`, 92 tests |
| 7. Session menu | Built | `surfaces/power/` (2 files), 20 tests |
| 8. Window and layer rules | Built | `gen_layer_rules_lua.py`, 17 tests |
| 9. Tests and docs | Done | `docs/SURFACES.md`, this report |

**2,811 tests, OK, 7 skipped.** The 7 are the documented environment skips
(`luac`, and paths that cannot be exercised when a QML engine is present). Part 3
added 190 of them.

---

## What each task actually produced

**Bar.** One `BarBlocks.qml` laid out five ways, so a block cannot be missing from
one variant. `geometry.js` holds the floating rules, the centred bar's width cap and
the margin arithmetic. The engine caught two things reading could not: a nested
`Component` cannot see its `Loader`'s id, so `blockName` is declared on both, and
`Runtime.Theme` has no `surfaceRaised` token.

**Overview.** Ten tiles, uniformly scaled window rectangles, a search pill, keyboard
selection, and a context menu. The menu resolves to ordered steps rather than command
strings because Hyprland v0.57.2 has no address-targeted window dispatcher
([D-T3-02](DECISIONS.md)): closing an unfocused window is `focus, close`, and the
suite asserts the sequence through a recording fake compositor — then breaks the
order deliberately and shows it becomes `close, close`. Two defects surfaced:
`requestAction` emitted the move and then opened the chooser that emitted it again,
and `applyChooser` never re-validated the workspace, so a queued click could ask for
workspace 11.

**Launcher.** Seven modes behind one router in Python ([D-T3-03](DECISIONS.md)),
because two of them are security-relevant: the calculator goes through the existing
`ast`-based parser and never evaluates, and `>` accepts a closed verb list so an
unknown word is a search, not a run. cliphist was verified from its own readme before
being called, and its decoded bytes are kept as bytes all the way to `wl-copy`.
Absence and emptiness report different messages, because one of them means the
listener is not running.

**Media dock.** The pack's readout, exactly. Three arithmetic rules in
`media_format.js`; the one worth reading is that a `allowHours` flag printed a
75-minute track as `1:15:00 / 15:00`, and the fix was to remove the flag rather than
pass a better one.

**OSD.** Seven kinds, one surface, one clock. Two bugs found by the harness: a
boolean caps-lock state passed through a 0..1 clamp rendered "on" as "off", and made
the sticky check unable to see it change. Truth is now its own function.

**Lock screen.** hyprlock generated from the pack, per [D-T3-04](DECISIONS.md). The
date is added through the one `cmd[]` in the file, because hyprlock has no `$DATE`;
a test asserts there is exactly one, it is `date`, and it terminates. The avatar is
refused outside the home directory and outside the extensions hyprlock's record lists.

**Session menu.** The confirmation is a state machine, and a first press on a
destructive action returns no `run` key at all, so one press cannot run it however
the view is written. The harness found the bug that design exists to prevent: the
view forwarded every press as a choice, so the first press on "Restart" restarted.

**Layer rules.** Generated per surface, with the namespace names read out of
`SurfaceHost.qml` rather than hard-coded, so a seventh surface fails the suite instead
of shipping unfrosted ([D-T3-06](DECISIONS.md)). The pack schema gained an optional
`layer_rules`, and the vocabulary is validated twice because Hyprland only warns.

---

## Decisions made in this part

- **D-T3-01** Surfaces are pure views; adapters are thin.
- **D-T3-02** Window actions are focus-then-act — no address-targeted dispatcher.
- **D-T3-03** The launcher's modes are decided in Python, not in QML.
- **D-T3-04** The lock screen is hyprlock, generated, with the reason the Quickshell
  surface is not shipped: a lock screen that fails to appear is unrecoverable, and
  PAM through a second process written from a manual is a security surface with no
  evidence.
- **D-T3-05** The session menu is the confirmation, and no session action sits on a
  key. `Super+X` was already resize mode, so no letter was taken.
- **D-T3-06** Layer rules are generated per surface; names come from the tree.

---

## Deliberately not done, and why

| Wanted | Status | Why |
| --- | --- | --- |
| Quickshell lock surface | Not shipped | D-T3-04: unrecoverable if wrong, untestable offscreen, and a second PAM path with no evidence |
| Shake on a wrong password | Not implemented | hyprlock's animation tree is `fade` and `inputField*` only; the field's fail colour and `fail_text` are what it offers |
| Media and notification count on the lock screen | Not implemented | hyprlock has no MPRIS or notification widget (`data/design/hyprlock.json`, `not_in_hyprlock`) |
| Window preview thumbnails | Not implemented | Part 3 allows icon tiles where the platform cannot export previews; this build draws titles |
| `Super+X` opening the menu | Not bound | Already resize mode for `mouse:273`; the menu is on `Super+Shift+E` and `Super+Shift+P` |
| Per-surface blur *in the pack* | Schema only | `layer_rules` is generated and wired; no rule has been applied to a running compositor |

## UNTESTED-LIVE

No compositor, no PipeWire, no MPRIS player, no cava and no hyprpicker on this
machine. So:

- No bar has been drawn; no pack has been applied to a session.
- No overview tile has been clicked, no window dragged, no preview captured.
- Nothing has been launched, copied or restored from the launcher; cliphist is not
  installed here.
- The media dock has only been fed synthetic spectrum samples.
- No OSD has appeared, and no colour has been picked with the lens.
- No lock screen has appeared, and no unlock has been attempted.
- No session action has been run from the menu — nothing was suspended, rebooted or
  shut down.
- No layer rule has been applied.

`docs/UNVERIFIED.md` carries each of these with the specific reason it is still open;
TP-21 is the package question for `cliphist` and `hyprpicker`, neither of which was
resolved through a package database.
