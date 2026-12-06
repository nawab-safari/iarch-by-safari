# surfaces/osd — the small popups

## Purpose

One surface draws every small popup the pack lists: volume, microphone,
brightness, caps lock, keyboard layout, the colour picker's result and the
screenshot confirmation. `osd_state.js` decides what is shown, for how long, and
whether a gauge belongs.

| Kind | Value | Duration | Gauge |
| --- | --- | --- | --- |
| `volume`, `microphone`, `brightness` | 0..1 fraction, clamped | 1.2 s | ring + percent |
| `caps-lock` | truth | 1.6 s | none — a word |
| `layout` | layout name | 1.4 s | none |
| `colour` | `#RRGGBB` | 4 s | none — a colour swatch |
| `screenshot` | the path message | 3 s | none |

## Inputs

`osd` — the adapter's `{state, now}`. The view owns no `Timer`: the adapter holds
the clock and calls `show()`/`visible()`.

## The rules worth knowing

- **The gauge appears only where a fraction means something.** An empty ring beside
  "Caps Lock on" reads as zero volume.
- **Caps lock is truth, not a fraction.** `true` passed through `fraction()` is
  clamped to 1, and an earlier version then compared `>= 0.5` to decide the word —
  so "on" rendered as "off" and the sticky check could never see it change. `truth()`
  is a separate function because it answers a separate question.
- **A sticky kind does not restart its clock.** Caps lock is a state; announcing it
  on every keypress would keep the OSD up for as long as the key was pressed.
- **One popup at a time.** A new kind replaces the old one.

## The colour picker and the screenshot toast

`iarch/lib/capture_args.py` builds the argument list — never a shell string:
`hyprpicker -n -f <hex|rgb|hsl|hsv|cmyk> [-a]`. `-n` is always present because a
coloured result would put escape codes into a JSON response, and `-z` is never
present because it disables the zoom lens the pack asks for. The printed colour must
be a full `#RRGGBB` or it is refused. `hyprpicker` is added to `install.sh` and its
package status is unverified — `docs/UNVERIFIED.md` TP-21.

## Verification

`tests/test_shell_osd_surface.py` — 30 tests, including
`tests/qml/OsdHarness.qml`, which builds every kind offscreen and asserts the
gauge/text/duration rules.

**UNTESTED-LIVE.** No popup has appeared on a session, no colour has been picked
with the lens, no screenshot has produced a toast. hyprpicker is not installed on
the machine that built this, so the argument list is verified against its manual
and not against the binary.
