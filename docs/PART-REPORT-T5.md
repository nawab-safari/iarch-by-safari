# Part 5 report — Notifications, control centre and the in-session overlays

The two centres, the dock, both sidebars and the diagnostics overlay. Every one of the
five builds offscreen in a real QML engine and has its rules asserted from a tested file;
**none of them has been drawn on a running session**, which is what UNTESTED-LIVE means
below and is the honest limit of this part.

| Task | State | Evidence |
| --- | --- | --- |
| 1. Notification centre | Built | `surfaces/notifications/` (2 files), 38 tests |
| 2. Control centre | Built | `surfaces/control/` (2 files), 26 tests |
| 3. Wiring into the panel | Done | `services/SurfaceContent.qml`, `Notifications.qml` |
| 4. Installer packages | Done | `install.sh` (`wl-clipboard`, `libnotify`), TP-21 |
| 5. Lint scope repaired | Done | `tests/test_shell_components.py`, four findings fixed |
| 6. Dock | Built | `surfaces/dock/` (2 files), 26 tests |
| 7. Both sidebars | Built | `surfaces/sidebar/` (2 files), 27 tests |
| 8. Diagnostics overlay | Built | `surfaces/diagnostics/` (2 files) + `services/Diagnostics.qml`, 60 tests |
| 9. Docs and version | Done | `docs/SURFACES.md`, this report, 0.7.4 |

**3,014 tests, OK, 6 skipped.** Part 5 added 155 of them. The six skips are the
documented environment ones: `luac` is not installed here, and a path that can only be
exercised when a QML engine is absent cannot run when it is present.

---

## What each task actually produced

**Notification centre.** `notification_centre.js` owns lifetime, ordering, expiry,
dismissal, history and grouping; `PureNotificationCentre.qml` draws them in three modes —
`toasts`, `history`, `grouped` — and asks, never withdraws. The rule that cost the most to
get right is `expireTimeout: -1` meaning *never* while `0` means *the server did not say*:
collapsing them drops every notification an application deliberately holds open. A hovered
card is excluded inside `expired()` rather than by cancelling a timer, because a timer
belongs to the adapter and cannot put back what it already withdrew.

**Control centre.** Tiles, their three-state availability, and a closed verb list the
surface cannot widen — the same shape Part 3 used for the launcher's `>`. `Unknown` and
`Off` never draw the same: Part 4's "unverified, never off" rule, reaching the shell.

**Installer packages.** `wl-clipboard` beside `cliphist`. `cliphist` is a watcher, not a
clipboard: it stores what `wl-paste --watch` hands it and restores through `wl-copy`, so
the `;` mode had a history binary it could never fill. `libnotify` came in for the
`notify-send` that `iarch-doctor` and several scripts call. TP-21 was amended in place
rather than left describing the old state.

**Lint scope.** The qmllint test named its files by hand, which is why both of this part's
first two surfaces went unlinted. It now derives the list from the tree and skips by
inspecting the file for a Quickshell import, not by trusting its name. Its first real run
found four findings, all fixed.

**Dock.** `dock_geometry.js` owns the fit, the slot placement, the hit-test and the run
indicator. A `Row` measures after it lays out, so a dock built from one runs off the edge
of a narrow display: the width is computed first, and a narrow screen gets fewer icons
rather than smaller ones. A press in the gap hits nothing; a record with no id is not
pressable; `running` with no window count still draws one dot, because "open" must never
draw as "closed".

**Sidebars.** One surface, `side: "left" | "right"`, because they differ only in which rows
they show. Seven flat label strings on the right and four on the left became grouped rows
with a kind, and a missing measurement says `Unavailable` rather than drawing a plausible
zero. `Unknown`, `Off` and `Unavailable` are three different words, and charging is never
inferred from a direction of change.

**Diagnostics overlay.** `iarch-anim` and `iarch-doctor` answer questions that only mean
something next to a live session, and both answer to a terminal. `diagnostics_report.js`
turns each `--json` answer into rows; `PureDiagnosticsOverlay.qml` draws them for twelve
seconds and withdraws itself; `services/Diagnostics.qml` is the only file that runs
anything. The rows were checked against the real payloads of both commands.

The rule it is built on: **a check that did not run is not a check that passed.**
`iarch-anim` prints `"verdict": "not-run"` when there is no `luac`, and `iarch-doctor`
prints `"searched": false` with a reason when `dbus-send` is absent — both are `unknown`,
never green, and the tool's own wording is carried into the row. A second rule: a non-zero
exit is a finding, not a crash. `iarch-doctor shell --json` exits 1 when it has something
to report, so the adapter parses stdout whenever it holds JSON and uses the exit code only
for the wording.

---

## The bugs this part found in its own work

Two were the harness being wrong, and saying so mattered more than fixing the code:

* the sidebar harness expected an empty record to draw nothing; seven `Unavailable` rows
  is the better answer, so the expectation was renamed and the code left alone;
  `test_additional_service_demand_and_placeholder_consumers` asserted that
  `root.brightnessLabel` still existed, which it no longer did — rewriting it to assert
  the placeholder repeater carries *no* label string caught the real risk.
* the diagnostics overlay's first draft warned whenever a preset switched an event off,
  which would have made every calm preset look broken; only an all-off list warns now. The
  dismissal handler never fired at all, because a signal handler on a derived property is
  not re-evaluated; it is a timer plus an explicit one-shot guard, so it asks to be
  dismissed exactly once whichever path arrives. Its first test run also showed an absence
  being drawn as silence on the heading and an empty row above it, so `answered` became a
  real property.

The engine also caught what reading does not: `HoverHandler` has no `containsMouse`, and a
nested `Component` cannot see its `Loader`'s id.

---

## What this part deliberately did not do

**No second notification daemon.** `services/Notifications.qml` is a client of whatever
owns the bus, and `iarch_doctor.py` still only reports the seven process names it knows.
`NOT-05` stands.

**The overlay is not a registry surface.** The themed registry is six surfaces with five
keys each, agreed by `runtime/registry.js` and every `data/themes/*/layout.json`. The
overlay is not themed, nobody toggles it from a bar, and a seventh slot left `enabled`
could be reopened by `iarch.surface toggle` long after its answer was stale. It is a
transient window over its own IPC target, `iarch.diagnostics`
([D-2026-12-DIAG](DECISIONS.md)).

**No live-session claims.** `NOT-01` to `NOT-05` remain open in
[UNVERIFIED.md](UNVERIFIED.md): DND, replacement, history and the daemon question have not
been watched on a running session, and this report does not claim otherwise. The overlay,
the dock and both sidebars are UNTESTED-LIVE for the same reason — layer-shell placement
and real service bindings need a compositor.
