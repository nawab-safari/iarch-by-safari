# surfaces/power — the session menu

## Purpose

Lock, suspend, log out, restart, shut down — with the destructive three behind a
confirmation. The menu entry itself is a key that opens it; nothing here binds a
session-ending action to a key.

`power_actions.js` is the confirmation state machine:

| Step | Safe action | Destructive action |
| --- | --- | --- |
| first press | `{run: "lock"}` | `{armed: "reboot", confirmation: "Restart? …"}` — **no `run` key** |
| second press | — | `{run: "reboot"}` if the id matches and the answer arrives within `ARM_WINDOW_MS` (6 s) |

The absence of `run` on an armed action is the invariant: one press cannot run a
destructive action, and `tests/test_shell_power_surface.py` asserts that over the
whole closed set rather than over the three names it happens to know.

## Why a menu and not a key

`iarch/cli/iarch_keybinds.py` refuses to bind `session logout|reboot|shutdown` at
all — "bind the menu instead, which noctalia already draws". It is not a style
preference: a key that ends a session is a key that ends it by accident, and the
same file names lock and suspend as the only session actions a person can undo.
So `Super+X` and `Super+Shift+E` both open the menu, and the menu is the
confirmation.

## Inputs

`state` (from `power_actions.js`), and optionally `battery` and `updatesPending` for
context before choosing "Restart" — drawn only when known, never guessed.

## Outputs

`actionChosen(id)` for a safe action, `actionConfirmed(id)` for a confirmed
destructive one, `armedChanged(step)` when the view arms itself. The adapter sends
the IPC; this folder contains no `noctalia`, `systemctl` or `loginctl` call.

## Verification

20 tests. The offscreen harness presses the buttons in the orders that matter:
safe once, destructive twice, the wrong button while armed, and after the window
has expired. **UNTESTED-LIVE:** no menu drawn, nothing suspended, rebooted or
shut down from it.
