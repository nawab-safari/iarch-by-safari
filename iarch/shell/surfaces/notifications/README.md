# Notification centre

The stack of toast cards and the list of what was missed, for the control centre and
the bar's badge.

## What is here

| File | What it is |
| --- | --- |
| `notification_centre.js` | Every rule with a wrong answer: how long a card lives, what is drawn and in what order, which cards have expired, what a dismiss leaves behind, how history and grouping are built. Pure JavaScript, `now` always passed in. |
| `PureNotificationCentre.qml` | A drawing of those answers. Three modes — `toasts`, `history`, `grouped` — and it only reports what a person did. |

`services/Notifications.qml` is the adapter: it owns the server, the bus and the clock.
`services/NotificationList.qml` is the older inline version this surface replaces.

## The three rules worth knowing

**`expireTimeout: -1` means never; `0` means the server did not say.** The spec's own
values, and collapsing them costs an application every notification it deliberately
holds open. `urgency: 2` also means never, because a critical notification a person has
not seen is exactly the one that must not disappear.

**A hovered card is never withdrawn.** The pause is honoured inside `expired()`, not by
cancelling a timer: a timer belongs to the adapter, two cards can expire in one tick, and
a rule that runs after the fact cannot put back what a timer already withdrew.

**A dismiss reports an id and does nothing else.** `afterDismiss()` answers the
survivors *and* the index that went, so the view can animate a move instead of a
rebuild — three cards jumping at once is the flicker this file exists to prevent.

## What a card draws

`NotificationCard.qml` from `../../components`, unchanged: title, body, optional image,
and the action buttons the notification itself declares. Text is `Text.PlainText`
everywhere and passes through `appLabel()`/`bodyText()`, which strip control characters
and bound the length. A notification's body is untrusted text from another process.

## Tests

`tests/test_shell_notification_centre.py` — 38 tests: the rules through Node, the
surface through `tests/qml/NotificationCentreHarness.qml` in a real QML engine offscreen
against a fake adapter.

**UNTESTED-LIVE.** No card has been drawn on a session. Hover-pause, the reveal motion
and whether a toast clears the bar are `NOT-02`, `NOT-03` and `NOT-01` in
`docs/UNVERIFIED.md`, and the second is the one that cannot be closed from here: it
needs a pointer, a toast and a clock.

Copyright (C) 2026 Safari — GPL-3.0-or-later
