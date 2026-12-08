# Part 5 progress — notifications, control centre and in-session overlays

Legend: **[x]** built, tested and committed. **UNTESTED-LIVE** needs a compositor or a
real session and is recorded in `docs/UNVERIFIED.md`.

- [x] **Notification centre.** `surfaces/notifications/` — `notification_centre.js` owns
      lifetime, ordering, expiry, dismissal, history and grouping; `PureNotificationCentre.qml`
      draws them in three modes. 38 tests, including the surface offscreen against a fake
      adapter. UNTESTED-LIVE: NOT-01/02/03.
- [x] **Control centre.** `surfaces/control/` — `control_centre.js` owns the tiles, the
      three-state availability and the closed verb list; `PureControlCentre.qml` draws them
      and presses nothing. 26 tests. UNTESTED-LIVE: NOT-05.
- [x] **Wiring.** `services/SurfaceContent.qml` now uses the tested notification surface
      instead of the inline `NotificationList`, and `Notifications.qml` gained the id lookup
      the card needs (`dismissById`).
- [x] **Installer packages.** `install.sh` now installs `wl-clipboard` beside `cliphist`,
      because `cliphist` is a watcher rather than a clipboard: it stores what `wl-paste
      --watch` hands it and restores through `wl-copy`, so the `;` mode had a history
      binary it could never fill. `libnotify` is in for the `notify-send` that
      `iarch-doctor` and several scripts call. TP-21 records the amendment.
- [x] **Two dead imports removed** and **the qmllint test's file list derived from the
      tree** instead of written by hand — the hand-written list is why both of this
      part's surfaces went unlinted, and its first real run found two more findings.
- [x] **Dock.** `surfaces/dock/` — `dock_geometry.js` owns the fit, the slot placement, the
      hit-test and the run indicator; `PureDock.qml` draws them. 26 tests. The dock
      namespace had existed since Part 3 with a README and nothing else.
- [x] **Both sidebars.** `surfaces/sidebar/` — one surface, `side: "left" | "right"`, with
      `sidebar_rows.js` deciding every string. 27 tests. They were seven flat label
      strings on the right and four on the left; they are grouped rows now, and a missing
      measurement says `Unavailable` rather than drawing a zero.
- [x] **In-session overlays.** `surfaces/diagnostics/` — `diagnostics_report.js` turns the
      `--json` answer of `iarch-anim current` and `iarch-doctor shell` into rows, and
      `PureDiagnosticsOverlay.qml` draws them; `services/Diagnostics.qml` is the only file
      that runs anything and `services/DiagnosticsWindow.qml` is the transient window.
      60 tests over 2 offscreen harnesses. The rules were checked against the real
      payloads of both CLIs, including the `not-run` verdict and the `searched: false`
      bus. Not a registry surface: `iarch.diagnostics` asks for it and it withdraws.
      UNTESTED-LIVE: no overlay has drawn on a session.
- [x] **`docs/PART-REPORT-T5.md`** and the version bump, at the end.

## What this part deliberately did not do

No second notification daemon was started or claimed: `services/Notifications.qml` is a
client of whatever owns the bus, and `iarch_doctor.py` still only *reports* the seven
process names it knows. NOT-05 stands.

The diagnostics overlay was not given a seventh slot in the themed surface registry. It
is not themed, nobody toggles it from a bar, and a surface left `enabled` in the registry
could be reopened by `iarch.surface toggle` long after its answer was stale. It is a
transient window over its own IPC target instead (D-2026-12-DIAG), and the shell keeps
its six-surface invariant, the one every `data/themes/*/layout.json` and
`runtime/registry.js` already agree on.
