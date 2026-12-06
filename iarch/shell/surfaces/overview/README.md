# surfaces/overview — the workspace overview

## Purpose

A full-screen overlay opened with Super+Tab and closed with Esc: a search pill, a
5×2 grid of workspace tiles with proportional window rectangles, keyboard
selection, and a context menu whose actions are resolved by a pure module rather
than by QML building a command.

| File | Responsibility |
| --- | --- |
| `PureOverview.qml` | The surface: search, `Flow` of app results, keyboard map, context menu, chooser |
| `OverviewGrid.qml` | Ten tiles, one grouped pass over the compositor model, drag to another tile |
| `WorkspaceChooser.qml` | The `Workspace 1`…`Workspace 10` popup for dump and swap |
| `window_actions.js` | Menu action → ordered steps; address validation; swap planning |

## The constraint that shapes it

This repository pins Hyprland v0.57.2 with a Lua config. Its dispatcher tree
(`data/design/keybinds.json`, read from `LuaBindingsDispatchers.cpp`) has **no
address-targeted window dispatcher**: `hl.dsp.window.close`, `.kill` and `.move`
act on the *focused* window, and the legacy `address:0x…` spelling belongs to a
config provider this version does not use.

So closing a window that is not focused is **two steps — focus, then close** — and
`window_actions.js` returns exactly that, in that order. A person right-clicking a
tile has looked at it; a dispatcher acting on whatever was focused before would
close something else. `resolve()` returns `steps` or a `reason`, never a command
string, and the adapter performs the steps.

## Inputs

`compositor` (a read-only adapter with `available`, `windows`, `monitors`,
`focusedWorkspace`, `activeWindow`, `requestWorkspace`, `focusWindow`,
`activateWorkspace`, `toggleSpecialWorkspace`), `launcher` (optional), `variant`
(`grid-bordered` or `grid-plain`) and `motionStyle`.

## Outputs

`closeRequested()`, `actionRequested(dispatcher, window, workspace)` and
`workspaceActivated`. The adapter turns those into compositor calls; nothing in
this folder calls Hyprland.

## Verification

`tests/test_shell_overview_surface.py` — 26 tests. `tests/qml/OverviewFakeHarness.qml`
is a fake compositor that records every request, so "close an unfocused window"
is asserted to produce `focus, close` in that order, and a deliberately broken
version is shown to produce `close, close` instead. The harness also proves dump
and swap emit one call each, that an out-of-range workspace never reaches the
compositor, and that an addressless window is refused in words.

**UNTESTED-LIVE.** No compositor: no tile has been drawn, no drag has moved a
window, and no window preview exists (Part 3 allows icon tiles when the platform
cannot export previews; this build draws titles).
