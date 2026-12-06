// Copyright (C) 2026 Safari — GPL-3.0-or-later
// What the OSD is showing, for how long, and how full the bar is.
//
// Inputs: a kind ("volume", "microphone", "brightness", "caps-lock", "layout",
// "colour", "screenshot"), a value where one applies, and the clock. Output: the
// presentation state the OSD item draws.
//
// Part 3 asks for volume, brightness, microphone, caps lock and keyboard layout
// popups plus a colour picker, a magnifier lens and a screenshot confirmation. They
// share one surface and one dismissal rule, so they share one state function: five
// Timers that each hide themselves would drift out of step the first time two of
// them were asked for in the same second.

//: Kinds the OSD knows. Closed, so the view cannot ask for a shape nothing draws.
var KINDS = ["volume", "microphone", "brightness", "caps-lock", "layout", "colour", "screenshot"]

//: Which kinds carry a 0..1 fraction and draw a gauge. Caps lock, layout, the
//: colour result and the screenshot toast are messages: a gauge with no meaning is
//: worse than no gauge.
var FRACTIONAL = { volume: true, microphone: true, brightness: true }

//: How long each kind stays. A volume change is a glance; a screenshot confirmation
//: has a path in it that a person may want to read, so it stays twice as long.
var DURATIONS = {
    "volume": 1200,
    "microphone": 1200,
    "brightness": 1200,
    "caps-lock": 1600,
    "layout": 1400,
    "colour": 4000,
    "screenshot": 3000
}

//: Caps lock is a state, not an event. Repeating it while it is already shown must
//: not restart the timer forever, or an OSD that announced "Caps Lock on" stays up
//: as long as the key is bounced.
var STICKY = { "caps-lock": true }

function duration(kind) {
    return DURATIONS[kind] !== undefined ? DURATIONS[kind] : 0
}

//: Clamp a value that came from a device. A brightness or volume above 1 is shown
//: as full rather than overflowing its gauge, and a NaN is shown as zero rather
//: than as a gauge with no fill and no explanation.
function fraction(value) {
    if (typeof value !== "number" || !Number.isFinite(value)) return 0
    return Math.max(0, Math.min(1, value))
}

//: A truth value for the word-shaped kinds. Caps lock arrives as a boolean from
//: the Keyboard adapter; it is stored as 1 or 0 here. An earlier version passed
//: `true` through fraction(), which coerced it to 1 and then compared it with
//: >= 0.5 to decide the word -- so "Caps Lock on" rendered as "Caps Lock off", and
//: the sticky check could never see it turn off because 1 and 0 both became the
//: same clamped number. Truth is a separate function for a separate question.
function truth(value) {
    if (value === true) return 1
    if (value === false) return 0
    if (typeof value === "number" && Number.isFinite(value)) return value > 0 ? 1 : 0
    return 0
}

//: How a kind stores its value: a clamped fraction, or a word's truth.
function encode(kind, value) {
    return FRACTIONAL[kind] ? fraction(value) : truth(value)
}

//: The state after an event at time `now`.
//:
//: Returns `{kind, value, label, shownAt, visible}`. `changed` says whether the
//: visible thing actually changed, which is the question a sticky kind asks.
function show(previous, kind, value, now, label) {
    if (KINDS.indexOf(kind) < 0) return previous || null
    var state = previous && typeof previous === "object" ? previous : null
    var nextValue = encode(kind, value)
    var same = state !== null && state.kind === kind && Math.abs((state.value || 0) - nextValue) < 0.001
    if (STICKY[kind] && same) {
        // Already showing the same sticky message: leave its clock alone.
        return state
    }
    return {
        kind: kind,
        value: nextValue,
        label: typeof label === "string" ? label.slice(0, 120) : "",
        shownAt: typeof now === "number" ? now : 0,
        visible: true
    }
}

//: Whether the current state is still on screen at `now`.
function visible(state, now) {
    if (!state || typeof state !== "object" || !state.visible) return false
    if (typeof now !== "number") return false
    return now - state.shownAt < duration(state.kind)
}

//: The bar of text the OSD shows, which is what a person actually reads.
//:
//: Volume and microphone read as percentages; brightness the same; caps lock says
//: on or off; layout names the layout; colour is the hex value the picker printed;
//: a screenshot is the confirmation text the capture service supplied.
function describe(state) {
    if (!state || typeof state !== "object") return ""
    if (state.label) return state.label
    switch (state.kind) {
    case "volume": return "Volume " + Math.round(fraction(state.value) * 100) + "%"
    case "microphone": return "Microphone " + Math.round(fraction(state.value) * 100) + "%"
    case "brightness": return "Brightness " + Math.round(fraction(state.value) * 100) + "%"
    case "caps-lock": return truth(state.value) > 0 ? "Caps Lock on" : "Caps Lock off"
    case "layout": return "Layout"
    case "colour": return "colour"
    case "screenshot": return "Screenshot"
    default: return ""
    }
}

//: The accent bar's fill, 0..1, for the kinds that draw a gauge. A message kind
//: returns null so the view hides the gauge instead of drawing an empty one.
function gauge(state) {
    if (!state || !FRACTIONAL[state.kind]) return null
    return state.value
}

if (typeof module !== "undefined" && module.exports)
    module.exports = { KINDS: KINDS, FRACTIONAL: FRACTIONAL, DURATIONS: DURATIONS,
                       duration: duration, fraction: fraction, truth: truth, encode: encode,
                       show: show, visible: visible, describe: describe, gauge: gauge }
