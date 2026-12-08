// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The dock's arithmetic: how many icons fit, how wide the dock is, and what an
// icon press means. Pure numbers and plain objects.
//
// Inputs: the number of pinned applications, an icon size, a gap and the screen
// width. Outputs: a width that fits on screen, a slot count, and the geometry each
// icon occupies. Nothing here reads a file, starts a process or knows what an
// application is.
//
// Why the width is computed rather than measured: a dock that is laid out from
// whatever its children happen to measure will run off the edge of a narrow
// display, and the failure looks like a rendering bug rather than an arithmetic
// one. Bounding it here means a pack with forty pinned applications produces a
// dock that fits, not a dock that is a third of a metre wide.
//
// UNTESTED-LIVE: no dock has been drawn on a session.

//: The most icons a dock draws before it stops growing. Past this the dock is a
//: second launcher, and a launcher already exists.
var MAX_ICONS = 16

//: The smallest an icon may be drawn, in pixels. Below this the glyphs are
//: indistinguishable and the dock becomes a row of coloured squares.
var MINIMUM_ICON = 16

//: The space reserved at either end, in pixels, so the first and last icon are not
//: flush against the dock's rounded edge.
var EDGE_PADDING = 8

/** A finite number inside a range, or the fallback. */
function bounded(value, minimum, maximum, fallback) {
    var number = typeof value === "number" ? value : Number(value)
    if (!isFinite(number)) return fallback
    return Math.min(maximum, Math.max(minimum, number))
}

/**
 * How many icons to draw.
 *
 * The pack's list is the ceiling, then the screen is: a dock whose widest possible
 * layout does not fit gets fewer icons rather than smaller ones, because shrinking
 * an icon to fit is a dock nobody can read. `MAX_ICONS` is the hard ceiling.
 */
function iconCount(apps, iconSize, gap, screenWidth) {
    var requested = Array.isArray(apps) ? apps.length : 0
    if (requested <= 0) return 0
    var size = bounded(iconSize, MINIMUM_ICON, 256, 40)
    var spacing = bounded(gap, 0, 64, 8)
    var available = bounded(screenWidth, 0, 100000, 0) - EDGE_PADDING * 2
    if (available <= 0) return Math.min(requested, MAX_ICONS)
    // Each icon costs its size plus the gap after it; the last one has no gap.
    var perIcon = size + spacing
    var fit = Math.floor((available + spacing) / perIcon)
    return Math.max(0, Math.min(requested, MAX_ICONS, fit))
}

/** The dock's own width for a given number of icons, capped at the screen. */
function dockWidth(count, iconSize, gap, screenWidth) {
    var size = bounded(iconSize, MINIMUM_ICON, 256, 40)
    var spacing = bounded(gap, 0, 64, 8)
    var icons = bounded(count, 0, MAX_ICONS, 0)
    var natural = icons > 0 ? icons * size + (icons - 1) * spacing + EDGE_PADDING * 2
                            : EDGE_PADDING * 2
    return Math.min(natural, bounded(screenWidth, 0, 100000, natural))
}

/**
 * Where each icon sits, in paint order, as `{x, width, index}`.
 *
 * Returned rather than left to a Row, because the dock has to know its own width
 * before it can be centred, and a Row measures after it lays out.
 */
function slots(count, iconSize, gap) {
    var size = bounded(iconSize, MINIMUM_ICON, 256, 40)
    var spacing = bounded(gap, 0, 64, 8)
    var icons = bounded(count, 0, MAX_ICONS, 0)
    var out = []
    for (var index = 0; index < icons; index++) {
        out.push({
            index: index,
            x: EDGE_PADDING + index * (size + spacing),
            width: size
        })
    }
    return out
}

/**
 * What pressing an icon means.
 *
 * Three answers and nothing else: `focus` for a window that is already open,
 * `launch` for one that is not, and `null` for a slot that names nothing. A dock
 * that returned an argument list would be a launcher with a different shape, which
 * is the thing the closed-verb rule exists to prevent everywhere else.
 */
function press(app) {
    if (!app || typeof app !== "object") return null
    var id = typeof app.id === "string" ? app.id.trim() : ""
    if (!id) return null
    if (app.running === true) return { verb: "focus", id: id }
    return { verb: "launch", id: id }
}

/**
 * The indicator under an icon: whether the application is running, and how many
 * windows it has.
 *
 * Both are bounded, because a dot count that grows with a browser's tabs is a dock
 * whose indicator is longer than the dock.
 */
function indicator(app) {
    if (!app || typeof app !== "object") return { running: false, dots: 0 }
    var windows = bounded(app.windows, 0, 99, 0)
    var running = app.running === true || windows > 0
    // A running application with no window count still gets one dot: "open" must
    // never draw as "closed", which is the three-state rule in a smaller place.
    if (running && windows < 1) windows = 1
    return { running: running, dots: Math.min(windows, 3) }
}

/**
 * Which icon a pointer at `x` is over, or -1.
 *
 * The dock handles clicks on itself rather than on each icon so that a press in the
 * gap between two icons is a press on nothing, not a press on whichever neighbour
 * happened to be nearer.
 */
function hitTest(slots_, x) {
    if (!Array.isArray(slots_) || typeof x !== "number" || !isFinite(x)) return -1
    for (var index = 0; index < slots_.length; index++) {
        var slot = slots_[index]
        if (x >= slot.x && x < slot.x + slot.width) return index
    }
    return -1
}

if (typeof module !== "undefined" && module.exports) {
    module.exports = {
        MAX_ICONS: MAX_ICONS, MINIMUM_ICON: MINIMUM_ICON, EDGE_PADDING: EDGE_PADDING,
        bounded: bounded, iconCount: iconCount, dockWidth: dockWidth, slots: slots,
        press: press, indicator: indicator, hitTest: hitTest
    }
}
