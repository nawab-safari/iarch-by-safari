// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Turn what the launcher knows into one ranked list of rows.
//
// Inputs: the routed mode and its argument, the application results from the
// helper, the emoji matches, a calculator answer and a conversion answer. Output:
// rows shaped `{kind, title, subtitle, id}`, ready for a ListView, with the first
// row selected.
//
// The point of doing this here rather than in QML is that a keyboard-driven list
// has to be deterministic: Enter activates row 0, and which row that is cannot
// depend on the order a service happened to reply in.

//: Kinds of row. Closed: the view switches on this to decide what Enter does.
var KINDS = ["application", "calculator", "conversion", "emoji", "web", "system", "clipboard", "message"]

//: What Enter does with each kind. The view must not invent an action.
var ACTIONS = {
    application: "launch",
    calculator: "copy",
    conversion: "copy",
    emoji: "copy",
    web: "open",
    system: "run",
    clipboard: "clipboard",
    message: "none"
}

//: Modes that answer with exactly one row, so the list is never a choice.
var SINGLE = { calculator: true, conversion: true, web: true }

function row(kind, title, subtitle, id) {
    if (KINDS.indexOf(kind) < 0) return null
    return { kind: kind, title: String(title === undefined || title === null ? "" : title).slice(0, 200),
             subtitle: String(subtitle === undefined || subtitle === null ? "" : subtitle).slice(0, 200),
             id: typeof id === "string" ? id.slice(0, 512) : "" }
}

//: One row explaining that nothing matched, or why a mode refused. A launcher that
//: shows an empty box reads as broken; one that says "no applications match" reads
//: as a search that found nothing.
function message(text) { return [row("message", text, "", "")] }

//: The ranked list for a routed query.
function build(routed, options) {
    if (!routed || typeof routed.mode !== "string") return message("Nothing to do")
    var settings = options || {}
    var limit = typeof settings.limit === "number" ? Math.max(1, Math.min(50, settings.limit)) : 12
    var rows = []

    if (routed.mode === "system") {
        if (!routed.argument) return message("Type a command after >")
        return [row("system", routed.argument, settings.commandHint || "Run", routed.argument)]
    }
    if (routed.mode === "calculator") {
        var answer = settings.answer
        if (answer === null || answer === undefined || answer === "") return message("That expression could not be evaluated")
        return [row("calculator", String(answer), routed.argument, String(answer))]
    }
    if (routed.mode === "conversion") {
        var converted = settings.answer
        if (converted === null || converted === undefined || converted === "") return message("Those units cannot be converted")
        return [row("conversion", String(converted), routed.argument, String(converted))]
    }
    if (routed.mode === "web") {
        if (!settings.engine) return message("No search engine is configured")
        return [row("web", "Search the web for \u201c" + routed.argument + "\u201d", settings.engineName || "", routed.argument)]
    }
    if (routed.mode === "clipboard") {
        var entries = Array.isArray(settings.clipboard) ? settings.clipboard : null
        // null means cliphist is not installed; an empty array means it is installed
        // and has nothing in it. The two read very differently to a person.
        if (entries === null) return message("Clipboard history needs cliphist")
        if (entries.length === 0) return message("Nothing has been copied this session")
        for (var c = 0; c < entries.length && rows.length < limit; ++c) {
            var entry = entries[c]
            if (!entry || typeof entry.id !== "string") continue
            rows.push(row("clipboard", String(entry.preview || "(empty)"),
                          entry.kind === "image" ? "Image" : "", entry.id))
        }
        return rows.length ? rows : message("No clipboard entry matches")
    }
    if (routed.mode === "emoji") {
        var emoji = Array.isArray(settings.emoji) ? settings.emoji : []
        if (emoji.length === 0) return message("No emoji match \u201c" + routed.argument + "\u201d")
        for (var e = 0; e < emoji.length && rows.length < limit; ++e) {
            var item = emoji[e]
            if (!item || typeof item.char !== "string") continue
            rows.push(row("emoji", item.char, ":" + String(item.name || "") + ":", item.char))
        }
        return rows.length ? rows : message("No emoji match")
    }

    // Applications and plain search share a path: the helper already ranked them
    // by relevance, then frequency, then name, so the order is kept as given.
    var applications = Array.isArray(settings.applications) ? settings.applications : []
    for (var i = 0; i < applications.length && rows.length < limit; ++i) {
        var application = applications[i]
        if (!application || typeof application.name !== "string") continue
        rows.push(row("application", application.name, String(application.comment || "").slice(0, 120),
                      String(application.id || "")))
    }
    if (rows.length === 0)
        return message(routed.argument ? "No application matches \u201c" + routed.argument + "\u201d" : "Type to search")
    return rows
}

//: Enter must never do the wrong thing on an empty list.
function activation(rows, index) {
    if (!Array.isArray(rows) || rows.length === 0) return null
    var position = typeof index === "number" && index >= 0 && index < rows.length ? Math.floor(index) : 0
    var chosen = rows[position]
    if (!chosen || !ACTIONS[chosen.kind] || ACTIONS[chosen.kind] === "none") return null
    return { action: ACTIONS[chosen.kind], row: chosen }
}

//: Wrap a selection move so Home/End and a list shorter than the view behave.
function move(index, delta, length) {
    if (!Number.isInteger(index) || !Number.isInteger(delta) || !Number.isInteger(length) || length <= 0) return 0
    return Math.min(length - 1, Math.max(0, index + delta))
}

if (typeof module !== "undefined" && module.exports)
    module.exports = { KINDS: KINDS, ACTIONS: ACTIONS, build: build, activation: activation, move: move, row: row }
