# Control centre

The grid of service tiles, beside the notification list, opened from the bar.

## What is here

| File | What it is |
| --- | --- |
| `control_centre.js` | Which tiles exist, what each says, what pressing one does, and the closed list of verbs. Pure JavaScript. |
| `PureControlCentre.qml` | A drawing of those answers. It reports `verbRequested` and changes nothing itself. |

`services/ControlCentre.qml` is the adapter, and the IPC it resolves verbs through is
the allowlist `scripts/iarch-control-center.sh` already publishes.

## The three rules worth knowing

**A service has three states and the third is the point.** Available, unavailable, and
*unknown* — available but unable to report. `Unknown` and `Off` are different words
because they mean opposite things, and drawing them the same is exactly the lie Part 4's
acceptance rule forbids the settings window: a machine missing something says unverified,
never off. A Wi-Fi card with no driver is not a card that is switched off.

**A tile carries a verb, never a command.** `"toggle-wifi"`, not `["noctalia", "msg",
...]`. This is the launcher's rule again: a tile whose contents are an argument list is
one refactor away from being an injected command, and the verbs are a closed list that a
test walks. An invented verb is refused in `effect()` before any adapter sees it.

**A tile that cannot act is not pressable.** No IPC means no allowlist, and no allowlist
means every tile is drawn disabled rather than as a set of buttons that do nothing. The
surface cannot widen the list by naming a verb the adapter never published.

## What it draws

Two columns of tiles by default, each showing a label and one honest detail line — a
percentage for volume, the SSID for Wi-Fi, `Muted` for a muted output (not `0%`, because
muting is its own bit and unmuting restores the level it was at). The panel's alpha comes
from the pack but has a floor: a control centre at 0% draws its controls on the desktop
behind it.

## Tests

`tests/test_shell_control_centre.py` — 26 tests: the rules through Node, the panel through
`tests/qml/ControlCentreHarness.qml` offscreen against a fake service map.

**UNTESTED-LIVE.** No tile has been pressed on a session. Whether a toast clears the bar
above this panel is `NOT-01`, and which daemon owns the notification bus is `NOT-05`.

Copyright (C) 2026 Safari — GPL-3.0-or-later
