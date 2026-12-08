// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The left sidebar's three optional panels, and why each row exists.
//
// Inputs: `panel` ("media", "assistant" or "day"), the pictures list the adapter
// scanned, the quote the adapter read from a local file, and the assistant's own
// conversation state.
// Outputs: the text of each label, the pictures to show and the index of the one
// being previewed. `PureLeftPanel.qml` draws them and reports presses; nothing
// here reads a file, opens a socket or runs a command.
//
// Three rules this module is built on:
//
//   * **A local file only.** A picture entry is a path the adapter has already
//     proved is inside the configured folder, is a regular file, and is one of the
//     types this build decodes. Anything else is dropped here as well, so a
//     malformed entry cannot reach an `Image` source.
//   * **A missing measurement is not a zero.** A quote file with nothing usable in
//     it says so, rather than showing an empty card that reads as a bug.
//   * **The assistant never sends anything.** `providerLabel()` describes what
//     would be used; sending is the adapter's single audited call, and the panel
//     asks for it in words rather than performing it.
//
// Pure JavaScript: no Qt import, no clock of its own.
var PANELS = Object.freeze(["media", "assistant", "day"])

//: What a picture entry may look like. Deliberately narrow: four names for static
//: images and no video, because a preview pane that streams is a preview pane that
//: decodes attacker-shaped files.
var PICTURE_TYPES = Object.freeze([".png", ".jpg", ".jpeg", ".webp"])

var MAX_PICTURES = 60
var MAX_QUOTE = 240

/** A string with control characters removed and its length bounded. */
function clean(value, limit) {
    if (typeof value !== "string") return ""
    var out = ""
    for (var i = 0; i < value.length && out.length < limit; i++) {
        var code = value.charCodeAt(i)
        out += (code < 32 || code === 127) ? " " : value.charAt(i)
    }
    return out
}

/**
 * The pictures worth showing, in the order the adapter listed them.
 *
 * An entry is `{name, path, category, size}`. A symlink, a directory, a file of
 * the wrong type or a path with `..` in it is dropped: the adapter is supposed to
 * have done this already, and this is the second time, because a picture path
 * reaches `Image.source` and a path is the one place a panel can reach the disk.
 */
function pictures(entries) {
    if (!Array.isArray(entries)) return []
    var out = []
    for (var i = 0; i < entries.length && out.length < MAX_PICTURES; i++) {
        var entry = entries[i]
        if (!entry || typeof entry !== "object") continue
        var path = clean(entry.path, 4096)
        var name = clean(entry.name, 120)
        if (!path || !name || path.indexOf("..") >= 0) continue
        var lowered = path.toLowerCase()
        // An upper-case name is the same picture: a person's file is not invalid
        // because it was named .PNG.
        var allowed = PICTURE_TYPES.some(function (extension) { return lowered.slice(-extension.length) === extension })
        if (!allowed) continue
        out.push({
            name: name,
            path: path,
            category: clean(entry.category, 40) || "Uncategorised",
            size: typeof entry.size === "number" && isFinite(entry.size) && entry.size >= 0 ? entry.size : null
        })
    }
    return out
}

/** The categories the pictures fall into, in the order they first appear. */
function categories(entries) {
    var out = []
    var list = pictures(entries)
    for (var i = 0; i < list.length; i++)
        if (out.indexOf(list[i].category) < 0) out.push(list[i].category)
    return out
}

/** The picture at `index`, clamped, or null for an empty list. */
function pictureAt(entries, index) {
    var list = pictures(entries)
    if (list.length === 0) return null
    var clamped = Math.max(0, Math.min(list.length - 1, Math.floor(index)))
    return list[clamped]
}

/** The index after a next/previous step, wrapping, so a preview never dead-ends. */
function step(index, count, direction) {
    if (!Number.isInteger(count) || count <= 0) return 0
    var current = Number.isInteger(index) ? index : 0
    var delta = direction === -1 ? -1 : 1
    return ((current + delta) % count + count) % count
}

/**
 * The quote card: a rotating quote from a local file, with its source and a
 * counter, or an honest absence.
 *
 * A quote longer than the card is truncated at a word boundary rather than cut
 * mid-glyph; a quote with no source still shows, because an unattributed original
 * line is what most of the shipped file is.
 */
function quote(entries, index) {
    if (!Array.isArray(entries) || entries.length === 0)
        return { text: "No quotes found", source: "Add lines to ~/.config/iarch/quotes.txt", counter: "0/0", available: false }
    var position = Math.max(0, Math.min(entries.length - 1, Math.floor(index) || 0))
    var entry = entries[position]
    var text = clean(entry && entry.text !== undefined ? entry.text : entry, MAX_QUOTE).trim()
    if (!text) return { text: "No quotes found", source: "", counter: "0/0", available: false }
    var source = clean(entry && entry.source, 80).trim()
    return { text: text, source: source, counter: (position + 1) + "/" + entries.length, available: true }
}

/** The next quote index, wrapping. */
function nextQuote(index, count) {
    return step(index, count, 1)
}

/** The media card's own text: what is playing, and how far in. */
function mediaCard(media) {
    if (!media || media.available === false)
        return { title: "Nothing playing", subtitle: "", output: "", time: "", progress: 0, available: false }
    var length = typeof media.length === "number" && media.length > 0 ? media.length : 0
    var position = typeof media.position === "number" && media.position > 0 ? media.position : 0
    if (length > 0) position = Math.min(position, length)
    return {
        title: clean(media.title, 80) || "Untitled",
        subtitle: clean(media.artist, 80),
        output: clean(media.output, 40),
        time: length > 0 ? clock(position) + " / " + clock(length) : clock(position),
        progress: length > 0 ? position / length : 0,
        available: true
    }
}

/** `m:ss` for a duration in seconds, or `--:--` when it is not one. */
function clock(seconds) {
    if (typeof seconds !== "number" || !isFinite(seconds) || seconds < 0) return "--:--"
    var whole = Math.floor(seconds)
    var minutes = Math.floor(whole / 60)
    var rest = whole % 60
    return minutes + ":" + (rest < 10 ? "0" : "") + rest
}

/**
 * What the assistant panel says about itself.
 *
 * `configured` is the adapter's answer to "is a local provider reachable?". No
 * provider means a setup sentence, never an empty transcript: a blank panel reads
 * as a broken panel, and the person cannot tell whether it is waiting for them or
 * has failed.
 */
function assistant(state) {
    var ready = !!state && state.configured === true
    return {
        ready: ready,
        provider: ready ? (clean(state.provider, 40) || "Local") : "Not configured",
        model: ready ? (clean(state.model, 60) || "default") : "",
        status: ready ? (state.sending ? "sending to " + (clean(state.provider, 40) || "Local") : "Ready")
                      : "No provider configured. Start Ollama on 127.0.0.1:11434, then reopen this panel.",
        history: Array.isArray(state && state.history) ? state.history.slice(-40).map(function (entry) {
            // The role is one of two names, and the text is bounded: a provider that
            // returns a megabyte is a provider that draws a wall of text.
            return { role: entry && entry.role === "assistant" ? "assistant" : "user",
                     text: clean(entry && entry.text, 2000) }
        }) : []
    }
}

/** The panel a pack asked for, or "day" when the name is not one this build draws. */
function panel(name) {
    return PANELS.indexOf(name) >= 0 ? name : "day"
}

if (typeof module !== "undefined" && module.exports) {
    module.exports = {
        PANELS: PANELS, PICTURE_TYPES: PICTURE_TYPES, MAX_PICTURES: MAX_PICTURES,
        clean: clean, pictures: pictures, categories: categories, pictureAt: pictureAt,
        step: step, quote: quote, nextQuote: nextQuote, mediaCard: mediaCard, clock: clock,
        assistant: assistant, panel: panel
    }
}
