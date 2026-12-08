// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The notification centre's arithmetic: what is on screen, in what order, how long
// it stays, and what a dismiss does to the card next to it.
//
// Inputs: the records an adapter hands over — each `{id, appName, summary, body,
// urgency, timestamp, actions}` as Quickshell's NotificationServer supplies them.
// Outputs: pure values, never a widget and never a command. `PureNotificationCentre`
// draws them and `services/Notifications.qml` acts on them.
//
// Why this is separate from the adapter: everything below has a wrong answer that
// looks like nothing on screen. A card that vanishes one frame before the next one
// slides up is a flicker nobody reports. A countdown that restarts when a second
// notification arrives makes an old card look new. A dismiss that removes the wrong
// card is a notification nobody ever read. None of that is testable inside a
// Quickshell process, and all of it is arithmetic.
//
// Pure JavaScript. No Quickshell import, no clock of its own: `now` is always passed
// in, so a test can advance time without waiting.

//: How long a card stays on screen before it withdraws itself. The pack's urgency
//: handling is a separate concern; this is the fallback the shell uses when the
//: notification carries no `expireTimeout`.
var DEFAULT_TIMEOUT_MS = 6000
//: An urgent card stays until it is dealt with. Zero means "no timeout" rather than
//: "no time at all": the spec's own value for that is -1, and a card that vanishes at
//: once is the failure mode this constant exists to prevent.
var URGENT_TIMEOUT_MS = 0
//: The most cards the centre will draw at once. Beyond this the list is a scrolling
//: wall, and the oldest are the ones already missed.
var MAX_VISIBLE = 5
//: The most cards kept in history. Bounded so a noisy application cannot grow the
//: shell's memory without limit.
var MAX_HISTORY = 100
//: How long a card may be hovered before the pause is honoured. A pointer that
//: crosses a card on its way somewhere else must not pin it forever.
var MINIMUM_PAUSE_MS = 0

/** Clamp a number into a range, answering the fallback for anything not a number. */
function clamp(value, low, high, fallback) {
    var number = typeof value === "number" ? value : Number(value)
    if (!isFinite(number)) return fallback
    return Math.min(high, Math.max(low, number))
}

/**
 * How long one notification stays, in milliseconds. 0 means "until dismissed".
 *
 * Three inputs, in the order the spec gives them: an explicit `expireTimeout` on the
 * notification (where -1 means never and 0 means the server has no opinion), the
 * urgency, and this shell's default. The distinction that matters is between
 * "expireTimeout is 0" — the server did not set one, so ours applies — and
 * "expireTimeout is -1" — the server said never. Treating those the same makes an
 * application that deliberately holds a notification open lose it after six seconds.
 */
function lifetime(record, defaultTimeout) {
    var fallback = typeof defaultTimeout === "number" && isFinite(defaultTimeout) && defaultTimeout >= 0
        ? defaultTimeout : DEFAULT_TIMEOUT_MS
    if (!record) return fallback
    var urgent = urgency(record) >= 2
    var declared = record.expireTimeout
    if (typeof declared === "number" && isFinite(declared)) {
        if (declared < 0) return URGENT_TIMEOUT_MS
        if (declared > 0) return Math.min(declared, 86400000)
        // 0: the server left it to us, so the urgency decides.
    }
    return urgent ? URGENT_TIMEOUT_MS : fallback
}

/** 0 low, 1 normal, 2 critical. Anything else is normal, never critical by accident. */
function urgency(record) {
    if (!record) return 1
    var value = record.urgency
    // A null or missing urgency is *normal*, not low. `Number(null)` is 0 and
    // `Number(undefined)` is NaN, so coercing blindly made a record with no urgency
    // field read as the lowest band -- which is the difference between a card that can
    // be missed and one that holds the screen.
    if (value === null || value === undefined || value === "") return 1
    var number = typeof value === "number" ? value : Number(value)
    if (!isFinite(number)) return 1
    if (number >= 2) return 2
    if (number <= 0) return 0
    return 1
}

/** The string the card shows for its application, bounded and never markup. */
function appLabel(record) {
    // A missing record is labelled, not blanked: `appLabel({})` already answered
    // "Notification", and the two paths disagreeing made a card with no record draw an
    // empty line where its application should be.
    if (!record) return "Notification"
    var name = typeof record.appName === "string" ? record.appName : ""
    name = name.replace(/[\u0000-\u001f\u007f]/g, " ").trim()
    return name.slice(0, 120) || "Notification"
}

/**
 * The cards to draw, newest first, at most `MAX_VISIBLE` of them.
 *
 * Chronological order is the opposite of arrival order, and which one a person wants
 * depends on where they are looking: the newest card must be the one nearest the bar,
 * so the list is built newest-last and sliced from the end. Two records with the same
 * timestamp keep their arrival order, which is why the id is the tie-break and not the
 * timestamp alone — a burst from one application often shares a second.
 */
function visible(records, limit) {
    if (!Array.isArray(records)) return []
    var capped = typeof limit === "number" && limit > 0 ? limit : MAX_VISIBLE
    var usable = []
    for (var index = 0; index < records.length; index++) {
        var record = records[index]
        if (!record || record.seen === true) continue
        usable.push({ record: record, seq: index })
    }
    usable.sort(function (a, b) {
        var at = timestamp(a.record), bt = timestamp(b.record)
        if (at !== bt) return at - bt
        return a.seq - b.seq
    })
    var tail = usable.slice(Math.max(0, usable.length - capped))
    var out = []
    for (var i = tail.length - 1; i >= 0; i--) out.push(tail[i].record)
    return out
}

/** A record's own time in milliseconds, or 0 when it has none. */
function timestamp(record) {
    if (!record) return 0
    var value = record.timestamp
    var number = typeof value === "number" ? value : Number(value)
    return isFinite(number) ? number : 0
}

/**
 * Which cards have run out of time, given `now`.
 *
 * Returns the ids to withdraw, and never acts on a card that is being hovered: the
 * spec's hover-pause is a promise, and honouring it here -- rather than by cancelling a
 * timer the adapter owns -- is what makes it hold when two cards expire in one tick.
 * A card with a lifetime of 0 (never) is never returned.
 */
function expired(records, now, hoveredId, defaultTimeout) {
    if (!Array.isArray(records)) return []
    var ids = []
    for (var index = 0; index < records.length; index++) {
        var record = records[index]
        if (!record || record.seen === true) continue
        var id = String(record.id === undefined || record.id === null ? "" : record.id)
        if (id !== "" && id === String(hoveredId === undefined || hoveredId === null ? "" : hoveredId)) continue
        // The shell's own default, passed in, and never the record's own field: a
        // notification does not carry the timeout *we* would give it, and reading
        // `record.defaultTimeout` here made every card with no expireTimeout last zero
        // milliseconds -- which the harness caught as "asked to withdraw []".
        var life = lifetime(record, defaultTimeout)
        // A card the shell already withdrew is not expired a second time.
        if (life <= 0) continue
        var born = timestamp(record)
        if (born <= 0) continue
        if (now - born >= life) ids.push(record.id)
    }
    return ids
}

/**
 * What a dismiss does: the remaining visible records, and what moved into their place.
 *
 * The second half is the part worth testing. When card 2 of 5 withdraws, cards 3 to 5
 * must move up one, and a view that re-lays-out from scratch makes three cards jump at
 * once. The answer names the surviving ids in order so the view can animate a move
 * rather than a rebuild -- and the number is stable when nothing was removed, which is
 * what a "nothing happened" tick looks like.
 */
function afterDismiss(records, id) {
    if (!Array.isArray(records)) return { remaining: [], removedIndex: -1 }
    var remaining = []
    var removedIndex = -1
    for (var index = 0; index < records.length; index++) {
        if (removedIndex < 0 && records[index] && String(records[index].id) === String(id)) {
            removedIndex = index
            continue
        }
        remaining.push(records[index])
    }
    return { remaining: remaining, removedIndex: removedIndex }
}

/**
 * History: newest first, bounded, and one entry per notification.
 *
 * A duplicate id replaces the earlier entry rather than appearing twice, because a
 * notification that is updated in place -- a download's progress, a call's duration --
 * sends the same id again and a history that grew on every update would be a log of one
 * event.
 */
function history(records, limit) {
    if (!Array.isArray(records)) return []
    var capped = typeof limit === "number" && limit > 0 ? limit : MAX_HISTORY
    var seen = Object.create(null)
    var out = []
    for (var index = records.length - 1; index >= 0; index--) {
        var record = records[index]
        if (!record) continue
        var key = String(record.id === undefined || record.id === null ? "" : record.id)
        if (key === "") key = "anon:" + index
        if (seen[key]) continue
        seen[key] = true
        out.push(record)
        if (out.length >= capped) break
    }
    return out
}

/** How many of the records are unread, which is the bar badge's number. */
function unreadCount(records) {
    if (!Array.isArray(records)) return 0
    var count = 0
    for (var index = 0; index < records.length; index++) {
        if (records[index] && records[index].seen !== true) count++
    }
    return count
}

/**
 * Group by application for the grouped list, preserving arrival order inside a group
 * and putting the group with the newest notification first.
 *
 * The shipped `notification_groups.js` groups in arrival order and is used by the
 * adapter today; this is the same idea with the ordering the centre needs, and it is
 * here rather than there so the grouping the centre draws is the one a test can read.
 */
function groups(records) {
    if (!Array.isArray(records)) return []
    var order = [], byApp = Object.create(null)
    for (var index = 0; index < records.length; index++) {
        var record = records[index]
        if (!record) continue
        var app = appLabel(record)
        if (!byApp[app]) { byApp[app] = { app: app, records: [], newest: 0 }; order.push(app) }
        byApp[app].records.push(record)
        byApp[app].newest = Math.max(byApp[app].newest, timestamp(record))
    }
    order.sort(function (a, b) { return byApp[b].newest - byApp[a].newest })
    var out = []
    for (var i = 0; i < order.length; i++) out.push(byApp[order[i]])
    return out
}

/** The card's own body text, bounded and with control characters removed. */
function bodyText(record, limit) {
    var text = record && typeof record.body === "string" ? record.body : ""
    text = text.replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, " ")
    // Newlines are kept: a notification's own line breaks are part of what it says.
    var capped = typeof limit === "number" && limit > 0 ? limit : 1000
    return text.length > capped ? text.slice(0, capped) : text
}

if (typeof module !== "undefined" && module.exports) {
    module.exports = {
        DEFAULT_TIMEOUT_MS: DEFAULT_TIMEOUT_MS, URGENT_TIMEOUT_MS: URGENT_TIMEOUT_MS,
        MAX_VISIBLE: MAX_VISIBLE, MAX_HISTORY: MAX_HISTORY,
        clamp: clamp, lifetime: lifetime, urgency: urgency, appLabel: appLabel,
        visible: visible, timestamp: timestamp, expired: expired,
        afterDismiss: afterDismiss, history: history, unreadCount: unreadCount,
        groups: groups, bodyText: bodyText
    }
}
