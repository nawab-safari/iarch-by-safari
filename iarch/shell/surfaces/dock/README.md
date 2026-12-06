# surfaces/dock — the pinned applications

## Purpose

The dock: the applications a person pinned, each with an indicator saying whether it is
open, sized to the screen it is on. This directory held only this README until the surface
was built; `SurfaceHost.qml` was creating a `dock` namespace that drew two placeholder
labels.

## Inputs

`apps` — `{id, name, icon, running, windows}` records the adapter builds — plus
`iconSize`, `gap` and `screenWidth` from the pack's `layout.json`. All arithmetic lives in
`dock_geometry.js`; `PureDock.qml` reads numbers and draws.

## Outputs

`activated(id)` and `menuRequested(id, x, y)`. The dock launches nothing: what a press
means is `dock_geometry.press()`, and running it is the adapter's business.

## The rules worth knowing

**The dock is sized before it is laid out.** Its width comes from the same arithmetic that
places its icons, because the dock has to know its width before it can be centred — a Row
measures after it lays out, so a dock built from one runs off the edge of a narrow display
and looks like a rendering bug.

**A narrow screen gets fewer icons, not smaller ones.** Shrinking an icon to fit is a dock
nobody can read. `MAX_ICONS` is the hard ceiling past which a dock is a second launcher,
and a launcher already exists.

**A press in the gap between icons is a press on nothing.** The dock hit-tests its own
clicks rather than giving each icon a `MouseArea`, so a near-miss does not open whichever
neighbour happened to be closer.

**A press names a verb, never an argument list.** `focus` for a window that is already
open, `launch` for one that is not, `null` for a slot that names nothing — the same
closed-verb rule the launcher and the control centre follow.

**"Open" never draws as "closed".** A running application with no window count still gets
one dot, and a window count alone counts as running. If an icon fails to load, the
application's first letter is drawn instead: a broken-image box in the dock reads as a
broken application.

## Tests

`tests/test_shell_dock_surface.py` — 26 tests: the arithmetic through Node, the dock
through `tests/qml/DockHarness.qml` offscreen.

**UNTESTED-LIVE.** No dock has been drawn on a session, so the hover magnification, the
tooltip and the run indicator are unverified behaviour.

Copyright (C) 2026 Safari — GPL-3.0-or-later
