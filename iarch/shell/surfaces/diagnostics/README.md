# Diagnostics overlay

## Purpose

`iarch-anim` and `iarch-doctor` answer questions that only mean something next to a live
session: did the preset I just chose reach the disk, did the compositor accept it, is a
second shell engine still running, is some other daemon holding the notification bus.
Both tools answer to a terminal. This surface puts the answer on screen for the twelve
seconds it is worth reading, and then withdraws itself so it does not become part of the
desktop.

It draws; it does not ask. `iarch/shell/services/Diagnostics.qml` runs the two commands
and hands the parsed JSON here, and `diagnostics_report.js` decides every row and every
state. That split is what lets the whole surface be tested offscreen.

## Inputs

- `subject`: `"motion"` (from `iarch-anim current --json`) or `"shell"` (from
  `iarch-doctor shell --json`). Anything else draws nothing rather than guessing.
- `report`: the parsed JSON, or `null` when there is no answer. `null` is not a pass and
  it is not silence: it is one row saying the command has not answered.
- `shownAt` and `now`: the auto-dismiss clock, fed by the parent. A stale answer created
  past its deadline is dismissed on the first tick.
- `lifetimeMs`: how long the overlay stays, default 12000.

## Outputs

- `rows`: `{id, label, detail, state}` per line drawn, `state` one of `ok`, `warn`,
  `unknown`.
- `summary`: one line, the worst state of any row, with `unknown` above `ok`.
- `heading`: `Motion` or `Shell status`.
- `dismissRequested()`: emitted exactly once, on the deadline or on a click.

## The rule this surface is built on

**A check that did not run is not a check that passed.** `iarch-anim` prints
`"verdict": "not-run"` when there is no `luac` to check with, and `iarch-doctor` prints
`"searched": false` with a reason when `dbus-send` is absent. Those are the two most
common answers on a fresh machine, and drawing either as a green tick would be the exact
lie the fields exist to prevent. So an absent answer is `unknown`, an unrecognised one is
`unknown`, and the tool's own wording is carried into the row rather than replaced.

`warn` is kept for things a person would act on: a preset that did not reach the disk, a
compiler message, two engines running at once, a daemon holding the bus, reduced motion
turned on. A preset switching some events off is not a fault -- a calm preset exists to
do that -- so only an event list with nothing left enabled warns.

The two states that need acting on carry a mark (`!` for a warning, `?` for a check that
did not run); a passing row is plain text. Colour is never the only channel.

## Files

- `diagnostics_report.js` -- the rules, pure JavaScript, no process and no clock.
- `PureDiagnosticsOverlay.qml` -- the drawing, pure QtQuick.
- `../services/Diagnostics.qml` -- the Quickshell adapter that runs the commands.

UNTESTED-LIVE: nothing here has drawn on a real session.
