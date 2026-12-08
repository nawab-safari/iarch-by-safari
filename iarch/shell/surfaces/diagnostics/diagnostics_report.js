// Copyright (C) 2026 Safari — GPL-3.0-or-later
// What the in-session overlay shows when `iarch-anim` or `iarch-doctor` answers.
//
// Inputs: the JSON those two commands print (`iarch-anim current --json`,
// `iarch-doctor shell --json`), as parsed objects. Outputs: plain rows and a verdict,
// never a widget and never a command. `PureDiagnosticsOverlay.qml` draws them.
//
// Why the overlay exists at all: both tools answer questions that only mean something
// next to a live session, and both print them to a terminal a person is not sitting in.
// Typing a command to find out whether the animations you just changed actually took,
// or whether some other daemon is holding the notification bus, is a step backwards
// from pressing a key.
//
// The rule this file is built on is the one Part 4 set and the shell has now met three
// times: **a check that did not run is not a check that passed.** `iarch-anim` says
// `"verdict": "not-run"` when there is no `luac` to check with, and `iarch-doctor` says
// `"searched": false` with a note when `dbus-send` is absent. Drawing either as a green
// tick would be the exact lie those fields were added to prevent, so every row carries
// three states -- `ok`, `warn`, `unknown` -- and `unknown` is never drawn as `ok`.
//
// Pure JavaScript. No Quickshell import, no process, no clock.

//: The three states a row can be in. `unknown` is not a weaker `ok`.
var OK = "ok"
var WARN = "warn"
var UNKNOWN = "unknown"

/** A string with its control characters removed and its length bounded. */
function text(value, limit) {
    if (typeof value !== "string") return ""
    var capped = typeof limit === "number" && limit > 0 ? limit : 200
    var clean = value.replace(/[\u0000-\u001f\u007f]/g, " ").trim()
    return clean.length > capped ? clean.slice(0, capped) : clean
}

/** A finite number, or null. Never 0 standing in for "not measured". */
function numberOrNull(value) {
    if (typeof value === "number" && isFinite(value)) return value
    return null
}

/**
 * One row: `{id, label, detail, state}`.
 *
 * `state` is one of the three above and is decided here, not by the view, because a
 * view that chose its own colour could draw `unknown` green and no test would see it.
 */
function row(id, label, detail, state) {
    var settled = state === OK || state === WARN || state === UNKNOWN ? state : UNKNOWN
    return { id: String(id), label: text(label, 80), detail: text(detail, 240), state: settled }
}

// ---------------------------------------------------------------- the motion overlay

/**
 * The rows for one `iarch-anim --json` answer.
 *
 * Six rows, each answering a question a person actually asks after changing a preset:
 * what is in force, whether it reached the disk, whether the compositor accepted it,
 * whether the tools to check even exist, and how many events the plan carries.
 */
function motionRows(answer) {
    if (!answer || typeof answer !== "object") {
        return [row("answer", "Motion", "iarch-anim did not answer", UNKNOWN)]
    }
    var rows = []
    var effective = answer.effective || {}
    var state = answer.state || {}

    // What is in force, by the tool's own label rather than by its id.
    var preset = text(effective.label) || text(state.preset) || text(effective.preset)
    rows.push(row("preset", "Preset", preset || "Unknown",
                  preset ? OK : UNKNOWN))

    // A preset that did not reach the disk is a preset that will be gone after a reload.
    var matches = answer.on_disk_matches_state
    if (matches === true) {
        rows.push(row("disk", "On disk", "Matches what is applied", OK))
    } else if (matches === false) {
        rows.push(row("disk", "On disk", "Does not match what is applied — reload or re-apply", WARN))
    } else {
        rows.push(row("disk", "On disk", "Not checked", UNKNOWN))
    }

    // Speed, and whether motion is off entirely: the two things that make a slide feel
    // wrong without looking broken.
    var speed = numberOrNull(effective.multiplier)
    var reduced = effective.reduce_motion === true
    if (reduced) {
        rows.push(row("speed", "Speed", "Reduced motion is on — nothing animates", WARN))
    } else if (speed !== null) {
        rows.push(row("speed", "Speed", speed.toFixed(2) + "×", OK))
    } else {
        rows.push(row("speed", "Speed", "Unknown", UNKNOWN))
    }

    // The verification block is the one that matters. `not-run` with a reason is the
    // honest answer on a machine with no `luac`, and it must not draw as a pass.
    rows.push(verificationRow(answer.verification || {}))

    // How many events the plan carries, and how many of them the preset switches off.
    //
    // A switched-off event is not a fault: a preset that keeps a window from sliding is
    // doing its job, and warning about it would make every calm preset look broken -- a
    // false alarm on the path people take most. Only an event list with nothing left
    // enabled means motion cannot happen at all, and that is the one that warns.
    var events = Array.isArray(effective.events) ? effective.events : []
    if (events.length === 0) {
        rows.push(row("events", "Events", "No plan was resolved", UNKNOWN))
    } else {
        var off = events.filter(function (event) { return event && event.enabled === false })
        if (off.length === events.length) {
            rows.push(row("events", "Events",
                          "Every one of the " + events.length + " events is off", WARN))
        } else {
            var detail = events.length + " events"
            if (off.length > 0) detail += " \u00b7 " + off.length + " off by the preset"
            rows.push(row("events", "Events", detail, OK))
        }
    }

    // Anything the tool warned about, named rather than counted.
    var warnings = Array.isArray(answer.warnings) ? answer.warnings : []
    if (warnings.length > 0) {
        rows.push(row("warnings", "Warnings",
                      warnings.map(function (item) { return text(item, 120) }).join("; "), WARN))
    }
    return rows
}

/**
 * The verification row, which is where this file earns its keep.
 *
 * `luac` and `configerrors` are each `null` when the check could not run, `true` when it
 * passed and a message when it failed. `not-run` is the common case on a machine that
 * has no Lua compiler, and it is `unknown` -- not a pass, and not a failure either.
 */
function verificationRow(verification) {
    // The command's answer is a parsed object, but a missing or malformed answer
    // arrives as null: reading `.verdict` off it threw out of the overlay instead of
    // drawing the Unknown row this file exists to draw.
    if (!verification || typeof verification !== "object") verification = {}
    var verdict = text(verification.verdict)
    var luac = verification.luac
    var configErrors = verification.configerrors
    var reasons = []
    if (luac === null || luac === undefined) reasons.push("no luac to check with")
    else if (luac !== true) reasons.push("luac refused the file: " + text(luac, 120))
    if (configErrors === null || configErrors === undefined) reasons.push("no compositor to ask")
    else if (configErrors !== true) reasons.push(text(configErrors, 120))

    if (verdict === "pass" || (luac === true && configErrors === true)) {
        return row("verification", "Verified", "The file compiles and the compositor accepted it", OK)
    }
    if (verdict === "fail" || luac === false || configErrors === false) {
        return row("verification", "Verified", reasons.join(" · ") || "The check failed", WARN)
    }
    // `not-run` and anything unrecognised land here on purpose: an answer this file does
    // not understand is not a pass.
    return row("verification", "Verified",
               "Not checked — " + (reasons.join(" · ") || "not run"), UNKNOWN)
}

/** The overlay's own verdict: the worst state any row is in, with `unknown` above `ok`. */
function worst(rows) {
    if (!Array.isArray(rows) || rows.length === 0) return UNKNOWN
    var sawWarning = false
    for (var index = 0; index < rows.length; index++) {
        var state = rows[index] ? rows[index].state : UNKNOWN
        if (state === WARN) sawWarning = true
        else if (state === UNKNOWN && !sawWarning) sawWarning = true
    }
    return sawWarning ? WARN : OK
}

/** A one-line summary of a set of rows, for the overlay's heading. */
function summarise(rows) {
    if (!Array.isArray(rows) || rows.length === 0) return "Nothing to report"
    var worstState = worst(rows)
    var unknowns = rows.filter(function (item) { return item && item.state === UNKNOWN })
    var warnings = rows.filter(function (item) { return item && item.state === WARN })
    if (worstState === OK) return "Everything checked out"
    var parts = []
    if (warnings.length > 0) parts.push(warnings.length + " to look at")
    if (unknowns.length > 0) parts.push(unknowns.length + " not checked")
    return parts.join(" · ") || "Nothing to report"
}

// ------------------------------------------------------------------ the shell overlay

/**
 * The rows for one `iarch-doctor shell --json` answer.
 *
 * Three questions: which engine is running, does anything disagree with the record, and
 * who owns the notification bus. The third is the one that can say `unknown` with a
 * reason, because `dbus-send` is often absent and the tool says so rather than guessing.
 */
function shellRows(answer) {
    if (!answer || typeof answer !== "object") {
        return [row("answer", "Shell", "iarch-doctor did not answer", UNKNOWN)]
    }
    var rows = []
    var engines = answer.engines || {}

    // The engines, by whether they were found and by how many processes answered.
    ;["classic", "dynamic"].forEach(function (key) {
        var engine = engines[key] || {}
        var name = text(engine.name) || key
        var pids = Array.isArray(engine.pids) ? engine.pids : []
        if (engine.searched === false) {
            rows.push(row(key, name, "Not searched — " + (text(engine.note) || "no tool to look with"), UNKNOWN))
        } else if (pids.length > 0) {
            rows.push(row(key, name, "Running as pid " + pids.slice(0, 3).join(", "), OK))
        } else {
            rows.push(row(key, name, "Not running", OK))
        }
    })

    // The record: which engine the person chose, and whether that is what is running.
    var record = answer.record || {}
    var chosen = text(record.engine)
    if (record.stored === false) {
        rows.push(row("record", "Recorded engine", "No switch has been recorded", UNKNOWN))
    } else if (chosen) {
        rows.push(row("record", "Recorded engine", chosen, OK))
    } else {
        rows.push(row("record", "Recorded engine", "Unknown", UNKNOWN))
    }

    // Violations are the reason this check exists: two engines at once, or an engine the
    // record does not name. Named, not counted.
    var violations = Array.isArray(answer.violations) ? answer.violations : []
    rows.push(violations.length === 0
        ? row("violations", "Conflicts", "None", OK)
        : row("violations", "Conflicts",
              violations.map(function (item) { return text(item, 120) }).join("; "), WARN))

    // Who owns the bus. `searched: false` is the honest absence, and it stays unknown.
    var notification = answer.notification || {}
    if (notification.searched === false) {
        rows.push(row("bus", "Notification bus",
                      "Not asked — " + (text(notification.note) || "no tool to ask with"), UNKNOWN))
    } else if (notification.unique_name) {
        rows.push(row("bus", "Notification bus",
                      text(notification.unique_name) + (notification.engine ? " (" + text(notification.engine) + ")" : ""),
                      OK))
    } else {
        rows.push(row("bus", "Notification bus", "Nobody holds it", WARN))
    }

    // Competing daemons, which is NOT-05: a search result rather than a proven fact, and
    // the row says which of the two it is.
    var daemons = answer.daemons || {}
    var names = Array.isArray(daemons.names) ? daemons.names : []
    if (names.length > 0) {
        rows.push(row("daemons", "Other daemons", names.map(function (n) { return text(n, 60) }).join(", "), WARN))
    } else if (daemons.searched === false) {
        rows.push(row("daemons", "Other daemons",
                      "Not searched — " + (text(daemons.note) || "no process list"), UNKNOWN))
    } else {
        rows.push(row("daemons", "Other daemons", "None found", OK))
    }
    return rows
}

/** Which overlay to draw for a subcommand name, or null for one this file does not draw. */
function kind(subject) {
    var name = text(subject)
    if (name === "motion" || name === "anim") return "motion"
    if (name === "shell" || name === "doctor") return "shell"
    return null
}

if (typeof module !== "undefined" && module.exports) {
    module.exports = {
        OK: OK, WARN: WARN, UNKNOWN: UNKNOWN,
        text: text, numberOrNull: numberOrNull, row: row,
        motionRows: motionRows, verificationRow: verificationRow,
        shellRows: shellRows, worst: worst, summarise: summarise, kind: kind
    }
}
