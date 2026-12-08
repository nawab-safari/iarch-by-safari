// Copyright (C) 2026 Safari — GPL-3.0-or-later
// What the Super+H overlay draws: the keyboard map as searchable rows.
//
// Inputs: the answer of `iarch-cheatsheet --json`, which is the same merged map the
// compositor's keybind file is rendered from -- `{query, terms, categories:[{category,
// rows:[...]}], count, source}`. Outputs: flat rows, groups, a filtered view and a
// one-line summary, never a widget and never a command.
//
// Why this is JavaScript and not QML: the filtering has one rule with a wrong answer
// that looks like a working overlay, and it is a rule the terminal overlay already
// learned. A single character is a **key**, not a search word. Type `t` on a cheatsheet
// and you mean the T key; matching every row whose description happens to contain a
// `t` answers `super t` with most of the map, which is the one reply a cheat sheet must
// never give. So the rule is here, in a file a test can call with a string, and the
// QML is a drawing of the answer.
//
// Two more states matter, and both are drawn as words rather than as colour:
//   * a row that is *held* -- reserved but not bound -- is not a shortcut, and must not
//     look like one;
//   * a row whose action runs something is told apart from one that dispatches to the
//     compositor, because "what will this key do" is the question the overlay answers.
//
// Pure JavaScript. No Quickshell import, no process, no clock.

/** A flat row: what the overlay needs to draw one line. */
function rowOf(item) {
    var keys = text(item && item.keys, 80)
    var description = text(item && item.description, 120)
    return {
        id: text(item && item.id, 120),
        keys: keys,
        description: description || keys || "Unnamed bind",
        category: text(item && item.category, 80) || "Uncategorised",
        detail: text(item && item.detail, 120),
        // The tool's own answer, not a guess: a row it did not mark bound is held.
        bound: !!(item && item.bound === true),
        locked: !!(item && item.locked === true),
        reserved: !!(item && item.reserved === true)
    }
}

/** A string with its control characters removed and its length bounded. */
function text(value, limit) {
    if (typeof value !== "string") return ""
    var capped = typeof limit === "number" && limit > 0 ? limit : 200
    var clean = value.replace(/[\u0000-\u001f\u007f]/g, " ").trim()
    return clean.length > capped ? clean.slice(0, capped) : clean
}

/** The flat rows of a `--json` answer, in the order the record groups them. */
function rowsOf(answer) {
    if (!answer || typeof answer !== "object") return []
    var categories = Array.isArray(answer.categories) ? answer.categories : []
    var rows = []
    for (var index = 0; index < categories.length; index++) {
        var group = categories[index]
        if (!group || typeof group !== "object") continue
        var members = Array.isArray(group.rows) ? group.rows : []
        for (var member = 0; member < members.length; member++) {
            var row = rowOf(members[member])
            // A category named by the group is the group's, whatever the row said:
            // the tool grouped them, and regrouping here would be a second opinion.
            if (text(group.category)) row.category = text(group.category, 80)
            if (row.id) rows.push(row)
        }
    }
    return rows
}

/** A query into the terms the filter ands together. */
function termsOf(query) {
    return text(query, 160).toLowerCase().split(/\s+/).filter(function (term) {
        return term.length > 0
    })
}

/** `SUPER + SHIFT + T` as `["super", "shift", "t"]`, lower-cased. */
function keyTokens(keys) {
    return text(keys, 80).split("+").map(function (part) {
        return part.trim().toLowerCase()
    }).filter(function (part) { return part.length > 0 })
}

/**
 * Whether every term matches the row.
 *
 * A one-character term has to be a key token; a longer one may match the key, the
 * description, the category or the detail. Terms are anded, so typing narrows.
 */
function matches(row, terms) {
    if (!row) return false
    if (!Array.isArray(terms) || terms.length === 0) return true
    var haystack = [row.keys, row.description, row.category, row.detail, row.id]
        .join(" ").toLowerCase()
    var tokens = keyTokens(row.keys)
    for (var index = 0; index < terms.length; index++) {
        var term = terms[index]
        if (term.length === 1) {
            if (tokens.indexOf(term) < 0) return false
        } else if (haystack.indexOf(term) < 0) {
            return false
        }
    }
    return true
}

/** The rows matching a query, in order. */
function filtered(rows, query) {
    var terms = termsOf(query)
    if (terms.length === 0) return Array.isArray(rows) ? rows.slice() : []
    return (Array.isArray(rows) ? rows : []).filter(function (row) {
        return matches(row, terms)
    })
}

/**
 * Rows into the groups the overlay draws: the categories with something to show,
 * in the record's order, and everything held last.
 *
 * Empty categories are dropped rather than drawn as a heading with nothing under it,
 * and the held group is last because it is the answer to a different question.
 */
function grouped(rows) {
    var list = Array.isArray(rows) ? rows : []
    var order = []
    for (var index = 0; index < list.length; index++) {
        var name = list[index].category
        if (order.indexOf(name) < 0) order.push(name)
    }
    var groups = []
    for (var group = 0; group < order.length; group++) {
        var members = list.filter(function (row) {
            return row.category === order[group] && row.bound
        })
        if (members.length > 0) groups.push({ category: order[group], rows: members })
    }
    var held = list.filter(function (row) { return !row.bound })
    if (held.length > 0) groups.push({ category: "Held but not bound", rows: held, held: true })
    return groups
}

/** How many rows a set of groups carries. */
function count(groups) {
    var total = 0
    for (var index = 0; index < (groups || []).length; index++) {
        total += (groups[index].rows || []).length
    }
    return total
}

/**
 * The one line above the list: what is on screen, and whether that is everything.
 *
 * "No shortcut matches" is a real answer and is drawn as a sentence; an empty list
 * drawn as nothing is an overlay that looks broken.
 */
function summary(groups, query) {
    var total = count(groups)
    var asked = text(query, 60)
    if (total === 0) return asked ? "No shortcut matches \u201c" + asked + "\u201d" : "No shortcuts"
    var noun = total === 1 ? "shortcut" : "shortcuts"
    return asked ? total + " " + noun + " matching \u201c" + asked + "\u201d" : total + " " + noun
}

/** The row a Return press would open, or null. Bounded, never a guess. */
function rowAt(rows, index) {
    if (!Array.isArray(rows) || rows.length === 0) return null
    var at = typeof index === "number" && isFinite(index) ? Math.floor(index) : 0
    if (at < 0) at = 0
    if (at >= rows.length) at = rows.length - 1
    return rows[at]
}

/** The index a move lands on: clamped, and wrapping only when there is more than one. */
function moved(current, delta, length) {
    if (!(length > 0)) return 0
    var start = typeof current === "number" && isFinite(current) ? Math.floor(current) : 0
    if (start < 0 || start >= length) start = 0
    if (length === 1) return 0
    var step = typeof delta === "number" && isFinite(delta) ? Math.floor(delta) : 0
    return ((start + step) % length + length) % length
}

if (typeof module !== "undefined" && module.exports) {
    module.exports = {
        text: text, rowOf: rowOf, rowsOf: rowsOf, termsOf: termsOf, keyTokens: keyTokens,
        matches: matches, filtered: filtered, grouped: grouped, count: count,
        summary: summary, rowAt: rowAt, moved: moved
    }
}
