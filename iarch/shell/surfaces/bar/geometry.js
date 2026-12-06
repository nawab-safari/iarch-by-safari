// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Geometry for the five bar variants. Pure arithmetic: given a screen and the
// pack's bar layout, say where each group of blocks sits and how tall the bar is.
//
// Inputs: numbers only (screen width/height, margins, block widths) and the
// variant name. Outputs: plain objects. Nothing here reads a file or a service,
// and every value is clamped so a pack with an absurd margin produces a bar on
// screen rather than a bar of negative width.

//: The five variants the pack may name, in the order Part 3 lists them.
var VARIANTS = ["hex", "pills", "center", "wide-stats", "wide-bell"]

//: Variants made of separate floating groups rather than one continuous bar.
var FLOATING = { pills: true, center: true }

//: Variants whose bar spans the screen edge. `center` is compact: it is centred
//: and sized to its content, with the corner cluster placed separately.
function isFloating(variant) { return FLOATING[variant] === true }

function bounded(value, minimum, maximum) {
    if (typeof value !== "number" || !Number.isFinite(value)) return minimum
    return Math.min(maximum, Math.max(minimum, value))
}

//: The gap between floating groups, capped at a quarter of the bar so three
//: pills cannot push each other off screen on a narrow display.
function groupGap(variant, gap, width) {
    if (!isFloating(variant)) return 0
    return bounded(gap, 0, Math.max(0, width / 4))
}

//: Height of the bar surface for a variant and the pack's `medium` size token.
//: `center` is deliberately shorter: it hugs its content.
function barHeight(variant, mediumSize) {
    var base = bounded(mediumSize, 0, 512) + blockPadding(variant)
    return variant === "center" ? Math.round(base * 0.8) : base
}

//: Inner padding a block gets inside its own pill in the floating variants.
function blockPadding(variant) { return isFloating(variant) ? 24 : 8 }

//: How much of the screen width the bar occupies. Full-width variants take the
//: screen minus margins; `center` takes its content up to a third of the screen.
function barWidth(variant, screenWidth, margin, contentWidth) {
    var available = Math.max(0, bounded(screenWidth, 0, 100000) - 2 * bounded(margin, 0, 1000))
    if (variant === "center") return Math.round(Math.min(available, Math.max(0, contentWidth), available / 3))
    return Math.round(available)
}

//: Where the bar's top-left corner goes, given the pack's surface position.
//: `center` is centred horizontally; `left`/`right` become vertical bars and are
//: handled by the caller rotating the content.
function barOrigin(variant, position, screenWidth, screenHeight, margin, width, height) {
    var m = bounded(margin, 0, 1000)
    var x = m, y = m
    if (variant === "center" || position === "center") x = Math.round((bounded(screenWidth, 0, 100000) - width) / 2)
    if (position === "bottom") y = Math.round(bounded(screenHeight, 0, 100000) - height - m)
    if (position === "right") x = Math.round(bounded(screenWidth, 0, 100000) - width - m)
    return { x: x, y: y }
}

//: Split the block list into the groups a variant draws separately.
//: `pills` is three groups (media | workspaces | clock and status), `center` is a
//: main bar plus a corner cluster, the others are one continuous run.
function groups(variant, blocks) {
    var list = Array.isArray(blocks) ? blocks.slice(0, 32) : []
    if (variant === "pills") {
        var media = list.filter(function (b) { return b === "media" })
        var workspaces = list.filter(function (b) { return b === "workspaces" })
        var rest = list.filter(function (b) { return b !== "media" && b !== "workspaces" })
        return [media, workspaces, rest].filter(function (group) { return group.length > 0 })
    }
    if (variant === "center") {
        var corner = list.filter(function (b) { return b === "wifi" || b === "bluetooth" })
        var main = list.filter(function (b) { return b !== "wifi" && b !== "bluetooth" })
        return [main, corner].filter(function (group) { return group.length > 0 })
    }
    return list.length ? [list] : []
}

//: The corner cluster's origin for `center`: screen-edge aligned, above the bar.
function cornerOrigin(screenWidth, margin, width, height) {
    var m = bounded(margin, 0, 1000)
    return { x: Math.round(bounded(screenWidth, 0, 100000) - width - m), y: m + height }
}

//: The angled cut at the ends of the hex bar, in pixels. Proportional to height
//: so a taller bar keeps the same visual angle.
function chamfer(variant, height, chamferToken) {
    var token = bounded(chamferToken, 0, 128)
    if (variant !== "hex" || token === 0) return 0
    return Math.round(Math.min(token, bounded(height, 0, 512) / 2))
}

//: Width to reserve for each block, from measured implicit widths. Unknown
//: entries are dropped rather than guessed at, so a block that failed to load
//: cannot silently widen the bar.
function widths(names, measured) {
    var out = []
    if (!Array.isArray(names)) return out
    for (var i = 0; i < names.length; ++i) {
        var value = measured && measured[names[i]]
        if (typeof value === "number" && Number.isFinite(value) && value >= 0) out.push({ name: names[i], width: Math.round(value) })
    }
    return out
}

if (typeof module !== "undefined" && module.exports)
    module.exports = { VARIANTS: VARIANTS, isFloating: isFloating, barHeight: barHeight, barWidth: barWidth,
                       barOrigin: barOrigin, groups: groups, cornerOrigin: cornerOrigin, chamfer: chamfer,
                       groupGap: groupGap, blockPadding: blockPadding, widths: widths }
