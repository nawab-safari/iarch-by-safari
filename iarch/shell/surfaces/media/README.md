# surfaces/media — the media dock and the compact media card

## Purpose

`PureMediaDock.qml` is the dock the pack calls `dock:media`: cover art with an
accent glow, title and artist, a previous/play/next pill, the centred
"00:55 / 03:13" readout, the spectrum drawn full width behind the controls, and
side chips for the album and the play state. `media_format.js` owns the arithmetic
the pack specifies — the clock, the readout, the seek bounds and the show/hide
rule.

The compact card already lived at `services/MediaCard.qml`; it is reused, not
reimplemented, and this module asserts it still builds and formats.

## Inputs

`media` (the `Media` adapter: `available, title, artist, album, artUrl, position,
length, playing, canToggle, canNext, canPrevious, canSeek, seek()`),
`visualizer` (the `Visualizer` adapter's `samples`, or null), `open`, `motionStyle`.

## Outputs

`toggleRequested()`, `nextRequested()`, `previousRequested()`, `seekRequested(s)`,
`dismissed()`. The dock never touches MPRIS or cava: it is handed an adapter.

## The rules worth knowing

- **A stream with no length** shows the position alone (`00:55`), not
  `00:55 / --:--`. A length of zero is "unknown", not "zero".
- **Hours are never suppressed.** `clock()` takes no flag; a 75-minute track reads
  `1:15:00` on both sides. An earlier `allowHours` flag printed `1:15:00 / 15:00`
  and the fix was to remove the flag rather than to pass a better one.
- **A seek past the end is refused, not clamped.** Clamping reports success for a
  seek that did not happen.
- **Visibility is a rule:** playing shows the dock, a pause leaves it for
  `IDLE_MS` (8 s) so the track can be read, and asking for it shows it even with
  nothing playing.
- **Only local cover art.** `CoverArt.safeSource` restricts the URL scheme; there
  is no network fetch for artwork anywhere in this folder.

## Verification

`tests/test_shell_media_surface.py` — 24 tests, including
`tests/qml/MediaHarness.qml`, which builds the dock and the card offscreen against
a fake player and asserts the exact readout from the pack.

**UNTESTED-LIVE.** No dock has been drawn on a session, no MPRIS player has been
driven through it, and the spectrum has only been fed synthetic samples: cava is
not installed on the machine that built this. The glow is an accent rectangle at
low opacity, not a shader, so it will be visibly simpler than a painted glow.
