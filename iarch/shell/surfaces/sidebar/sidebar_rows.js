// Copyright (C) 2026 Safari — GPL-3.0-or-later
// What each sidebar shows, in what order, and what a row means.
//
// Inputs: the service objects the adapter hands over (clock, todo, timer, stopwatch for
// the left; battery, network, audio, media, stats, brightness, bluetooth for the right).
// Outputs: grouped rows -- `{group, rows: [{id, label, detail, kind, value}]}` -- and
// nothing else. `PureSidebar.qml` draws them.
//
// Why this is a module rather than a Repeater of label strings: the shipped pane draws
// seven flat strings on the right and four on the left, so a person cannot tell a wifi
// network from a battery level, and "Battery unavailable" sits in the same list as
// "CPU 12%" with nothing to say which is which. A row that knows its group and its kind
// can be drawn with an icon and a name; a string cannot.
//
// The same rule Part 4 set for the settings app applies here: a number that is not
// known is not zero. `describe()` answers `null` for a value nobody has, and the row
// says "Unavailable" rather than drawing a plausible 0.
//
// Pure JavaScript. No Quickshell import, no clocks of its own: `now` is passed in.

//: The left sidebar: the day, and the things a person is counting.
var LEFT = Object.freeze(["today", "tasks", "timer", "stopwatch"])

//: The right sidebar: the machine's own state.
var RIGHT = Object.freeze(["battery", "network", "audio", "media", "system", "display", "bluetooth"])

//: The order a group's rows appear in, and the heading above them.
var GROUPS = Object.freeze({
    today: "Today", tasks: "Tasks", timer: "Timer", stopwatch: "Stopwatch",
    battery: "Power", network: "Network", audio: "Sound", media: "Media",
    system: "System", display: "Display", bluetooth: "Bluetooth"
})

/** A finite number, or null. Never 0 as a stand-in for "unknown". */
function numberOrNull(value) {
    if (typeof value === "number" && isFinite(value)) return value
    return null
}

/** A string with its control characters removed and its length bounded. */
function text(value) {
    if (typeof value !== "string") return ""
    return value.replace(/[\u0000-\u001f\u007f]/g, " ").trim().slice(0, 200)
}

/** A percentage from a 0..1 fraction, or null. Clamped, because a service can lie. */
function percent(fraction) {
    var value = numberOrNull(fraction)
    if (value === null) return null
    return Math.round(Math.min(1, Math.max(0, value)) * 100)
}

/** Seconds as `m:ss`, or `h:mm:ss` once it passes an hour. Null when unknown. */
function duration(seconds) {
    var value = numberOrNull(seconds)
    if (value === null || value < 0) return null
    var whole = Math.floor(value)
    var h = Math.floor(whole / 3600)
    var m = Math.floor((whole % 3600) / 60)
    var s = whole % 60
    var pad = function (n) { return n < 10 ? "0" + n : String(n) }
    return h > 0 ? h + ":" + pad(m) + ":" + pad(s) : m + ":" + pad(s)
}

/**
 * The battery row's detail.
 *
 * Charging is its own datum and is never inferred from a rising level: a battery at 40%
 * that is charging and one that is draining draw the same number and mean different
 * things, which is the whole reason a person looks at the row.
 */
function batteryDetail(service) {
    if (!service || service.available === false) return { label: "Battery", detail: "Unavailable" }
    var level = percent(service.percentage)
    if (level === null) return { label: "Battery", detail: "Unavailable" }
    var suffix = service.charging === true ? " · charging" : ""
    if (service.charging === true && numberOrNull(service.timeToFull) !== null) {
        suffix = " · " + duration(service.timeToFull) + " to full"
    } else if (service.charging !== true && numberOrNull(service.timeToEmpty) !== null) {
        suffix = " · " + duration(service.timeToEmpty) + " left"
    }
    return { label: "Battery", detail: level + "%" + suffix, value: level / 100 }
}

/** The network row: the SSID when connected, and an honest word when not. */
function networkDetail(service) {
    if (!service || service.available === false) return { label: "Network", detail: "Unavailable" }
    if (service.stateAvailable === false) return { label: "Network", detail: "Unknown" }
    var ssid = text(service.ssid)
    if (ssid) return { label: "Network", detail: ssid, value: 1 }
    var state = text(service.state)
    if (state) return { label: "Network", detail: state, value: 0 }
    return { label: "Network", detail: "Not connected", value: 0 }
}

/** The audio row: a volume percentage, and mute stated rather than shown as 0%. */
function audioDetail(service) {
    if (!service || service.available === false) return { label: "Sound", detail: "Unavailable" }
    if (service.muted === true) return { label: "Sound", detail: "Muted", value: 0 }
    var level = percent(service.volume)
    if (level === null) return { label: "Sound", detail: "Unavailable" }
    return { label: "Sound", detail: level + "%", value: level / 100 }
}

/** The media row: what is playing, or that nothing is. */
function mediaDetail(service) {
    if (!service || service.available === false) return { label: "Media", detail: "Nothing playing" }
    var title = text(service.title)
    if (!title) return { label: "Media", detail: "Nothing playing" }
    var artist = text(service.artist)
    return { label: "Media", detail: artist ? title + " — " + artist : title }
}

/** The system row: CPU and memory, and only what was measured. */
function systemDetail(service) {
    if (!service || service.available === false) return { label: "System", detail: "Unavailable" }
    var parts = []
    // A CPU percentage with no second sample to compare it to is not 0%, it is unknown.
    // Part 4's acceptance rule, and the reason this does not fall back to "0%".
    var cpu = numberOrNull(service.cpuPercent)
    if (cpu !== null && cpu >= 0) parts.push("CPU " + Math.round(cpu) + "%")
    var memory = percent(service.memoryFraction)
    if (memory !== null) parts.push("RAM " + memory + "%")
    if (parts.length === 0) return { label: "System", detail: "Unavailable" }
    return { label: "System", detail: parts.join(" · ") }
}

/** The display row: brightness, and whether night light is on. */
function displayDetail(brightness, nightlight) {
    var parts = []
    if (brightness && brightness.available !== false) {
        var level = numberOrNull(brightness.percent)
        if (level !== null) parts.push(Math.round(Math.min(100, Math.max(0, level))) + "%")
        else parts.push("Unavailable")
    } else {
        parts.push("Unavailable")
    }
    if (nightlight && nightlight.available !== false && nightlight.active === true) {
        parts.push("night light")
    }
    return { label: "Display", detail: parts.join(" · ") }
}

/** The bluetooth row: on, off, or unknown — never a guess. */
function bluetoothDetail(service) {
    if (!service || service.available === false) return { label: "Bluetooth", detail: "Unavailable" }
    if (service.stateAvailable === false) return { label: "Bluetooth", detail: "Unknown" }
    return { label: "Bluetooth", detail: service.powered === true ? "On" : "Off" }
}

/** The clock row: the date as the service formats it, or an honest absence. */
function todayDetail(services) {
    var clock = services ? services.clock : null
    if (!clock || clock.available === false) return { label: "Date", detail: "Unavailable" }
    var date = text(clock.dateText)
    return { label: "Date", detail: date || "Unavailable" }
}

/** The tasks row: how many are open, and the next one by name. */
function tasksDetail(service) {
    if (!service || service.available === false) return { label: "Tasks", detail: "Unavailable" }
    var items = Array.isArray(service.items) ? service.items : []
    var open = items.filter(function (item) { return item && item.done !== true })
    if (open.length === 0) return { label: "Tasks", detail: items.length ? "All done" : "None" }
    var first = open[0]
    var name = text(first && first.text)
    var suffix = open.length > 1 ? " · +" + (open.length - 1) : ""
    return { label: "Tasks", detail: (name || open.length + " open") + suffix, value: open.length / Math.max(1, items.length) }
}

/** A countdown or a stopwatch, both as `m:ss`. */
function counterDetail(service, label, key) {
    if (!service || service.available === false) return { label: label, detail: "Unavailable" }
    var value = duration(service[key])
    if (value === null) return { label: label, detail: "Unavailable" }
    if (service.running === true) value += " · running"
    return { label: label, detail: value }
}

/**
 * The rows for one sidebar, grouped, in the order the pack gives.
 *
 * `order` is the pack's list of group ids. An id this build has no group for is dropped
 * rather than drawn as an empty heading -- a pack written for a newer shell must not put
 * a blank section in a panel -- and a group whose service is missing still appears,
 * saying `Unavailable`, because a row that disappears is a row a person looks for.
 */
function rows(side, services, order) {
    var known = side === "left" ? LEFT : RIGHT
    var wanted = Array.isArray(order) && order.length ? order : known
    var out = []
    var state = services || {}
    for (var index = 0; index < wanted.length; index++) {
        var id = wanted[index]
        if (known.indexOf(id) < 0) continue
        var row = rowFor(id, state)
        if (!row) continue
        row.group = GROUPS[id] || id
        out.push(row)
    }
    return out
}

/** One row, or null when the id is not one this build knows. */
function rowFor(id, state) {
    switch (id) {
        case "today": return todayDetail(state)
        case "tasks": return tasksDetail(state.todo)
        case "timer": return counterDetail(state.timer, "Timer", "remaining")
        case "stopwatch": return counterDetail(state.stopwatch, "Stopwatch", "elapsed")
        case "battery": return batteryDetail(state.battery)
        case "network": return networkDetail(state.network)
        case "audio": return audioDetail(state.audio)
        case "media": return mediaDetail(state.media)
        case "system": return systemDetail(state.stats)
        case "display": return displayDetail(state.brightness, state.nightlight)
        case "bluetooth": return bluetoothDetail(state.bluetooth)
        default: return null
    }
}

/** The sidebar's heading, which differs between the two. */
function title(side) {
    return side === "left" ? "Today" : "System status"
}

if (typeof module !== "undefined" && module.exports) {
    module.exports = {
        LEFT: LEFT, RIGHT: RIGHT, GROUPS: GROUPS,
        numberOrNull: numberOrNull, text: text, percent: percent, duration: duration,
        batteryDetail: batteryDetail, networkDetail: networkDetail, audioDetail: audioDetail,
        mediaDetail: mediaDetail, systemDetail: systemDetail, displayDetail: displayDetail,
        bluetoothDetail: bluetoothDetail, tasksDetail: tasksDetail, counterDetail: counterDetail,
        rows: rows, rowFor: rowFor, title: title
    }
}
