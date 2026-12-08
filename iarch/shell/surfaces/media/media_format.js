// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Time formatting and visibility rules for the media dock.
//
// Inputs: a position and a length in seconds, and the timestamps of the last
// play and the last user interaction. Output: "03:13", "00:55 / 03:13", and
// whether the dock should be on screen.
//
// The pack asks for a centred "00:55 / 03:13" readout and a dock that slides up
// when playback starts and hides when idle. Both are arithmetic, so both are here
// where a test can reach them rather than in a MouseArea.

//: How long the dock stays after playback stops before it hides. Long enough to
//: read the track that just finished, short enough not to sit on the screen.
var IDLE_MS = 8000

//: A seek further than this from either end is refused rather than clamped into
//: the last second, which would look like a successful seek to the end.
var SEEK_SLACK_SECONDS = 1

//: mm:ss, or h:mm:ss past an hour. A length of 0 or a non-number is "--:--" so a
//: stream with no duration reads as unknown rather than as 00:00.
//:
//: There is deliberately no way to suppress the hours field. A version of this
//: function took an `allowHours` flag, and the one place that passed false was the
//: right-hand side of the readout -- which printed a 75-minute track as "15:00",
//: losing the hour rather than the flag. Any duration is rendered completely.
function clock(seconds) {
    if (typeof seconds !== "number" || !Number.isFinite(seconds) || seconds < 0) return "--:--"
    var total = Math.floor(seconds)
    var hours = Math.floor(total / 3600)
    var minutes = Math.floor((total % 3600) / 60)
    var rest = total % 60
    var pad = function (value) { return value < 10 ? "0" + value : String(value) }
    if (hours > 0) return hours + ":" + pad(minutes) + ":" + pad(rest)
    return pad(minutes) + ":" + pad(rest)
}

//: The readout under the controls: position and length, or just the position when
//: the player cannot report a length (a live stream).
function pair(position, length) {
    var left = clock(position)
    if (typeof length !== "number" || !Number.isFinite(length) || length <= 0) return left
    return left + " / " + clock(length)
}

//: A seek is accepted only when it lands inside the track.
function seekTarget(seconds, length) {
    if (typeof seconds !== "number" || !Number.isFinite(seconds) || seconds < 0) return null
    if (typeof length !== "number" || !Number.isFinite(length) || length <= 0) return null
    if (seconds > length + SEEK_SLACK_SECONDS) return null
    return Math.min(seconds, length)
}

//: Whether the dock should be visible.
//:
//: `playing` is the player's own state; `openedAt` is when a person last asked for
//: it; `now` is the clock. Playing always shows it. A pause leaves it up for
//: IDLE_MS so the track can be read, then it goes. A person asking for it shows it
//: even with nothing playing, because they may be about to start something.
function visible(playing, openedAt, now, idleMs) {
    if (playing) return true
    if (typeof openedAt !== "number" || typeof now !== "number") return false
    var window = typeof idleMs === "number" && idleMs >= 0 ? idleMs : IDLE_MS
    return now - openedAt < window
}

if (typeof module !== "undefined" && module.exports)
    module.exports = { IDLE_MS: IDLE_MS, clock: clock, pair: pair, seekTarget: seekTarget, visible: visible }
