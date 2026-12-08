// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The control centre's arithmetic: which tiles exist, what each says, and what
// pressing one is allowed to do.
//
// Inputs: the adapter's service objects -- audio, network, bluetooth, night light,
// game mode, DND -- and the pack's tile order. Outputs: pure tile descriptions with a
// `verb`, never a command string. `PureControlCentre` draws them and
// `services/ControlCentre.qml` resolves the verb through the allowlist that already
// exists for the control-centre script.
//
// Why a verb and not a command: this is the same rule the launcher follows. A tile
// that carries `["noctalia", "msg", ...]` is a tile whose contents came from the
// record, and a record that is one refactor away from being user-editable is a
// command injection waiting to happen. A tile carries `"toggle-mute"`; the adapter
// maps that to an IPC call it already publishes.
//
// Pure JavaScript. No Quickshell import, no state of its own: every function takes the
// services it reads and answers what to draw.

/** The verbs a tile may name. Anything else is refused rather than forwarded. */
var VERBS = Object.freeze([
    "toggle-mute", "volume-up", "volume-down",
    "toggle-wifi", "toggle-bluetooth", "toggle-nightlight",
    "toggle-dnd", "toggle-gamemode", "toggle-performance",
    "open-settings", "open-network", "open-bluetooth", "open-sound",
    "lock", "screenshot", "open-notifications"
])

/** What each tile is, in the order they appear when the pack says nothing. */
var TILES = Object.freeze([
    { id: "volume", glyph: "audio-volume-high", label: "Volume", verb: "toggle-mute" },
    { id: "wifi", glyph: "network-wireless", label: "Wi-Fi", verb: "toggle-wifi" },
    { id: "bluetooth", glyph: "bluetooth", label: "Bluetooth", verb: "toggle-bluetooth" },
    { id: "nightlight", glyph: "night-light", label: "Night light", verb: "toggle-nightlight" },
    { id: "dnd", glyph: "notifications-disabled", label: "Do not disturb", verb: "toggle-dnd" },
    { id: "gamemode", glyph: "applications-games", label: "Game mode", verb: "toggle-gamemode" }
])

/**
 * Whether a service object says it is working.
 *
 * Three questions, answered in this order, and the order is the point: a service that
 * is not available has nothing to say, and a service that is available but does not
 * know its own state (a Wi-Fi card with no driver) is not "on" -- it is unknown, and
 * unknown and off must never draw the same. That is Part 4's acceptance rule reaching
 * the shell.
 */
function availability(service) {
    if (!service || typeof service !== "object") return "unavailable"
    if (service.available === false) return "unavailable"
    if (service.stateAvailable === false) return "unknown"
    return "available"
}

/** The one line a tile shows under its label. */
function describe(tile, state) {
    var service = state ? state[tile.id] : null
    var kind = availability(service)
    if (kind === "unavailable") return "Not available"
    if (kind === "unknown") return "Unknown"
    if (tile.id === "volume") {
        var muted = !!(service && service.muted)
        if (muted) return "Muted"
        var level = numberOr(service && service.volume, -1)
        return level < 0 ? "Unknown" : Math.round(Math.min(1, Math.max(0, level)) * 100) + "%"
    }
    if (tile.id === "wifi") {
        var ssid = text(service && service.ssid)
        if (ssid) return ssid
        return service && service.enabled ? "On, not connected" : "Off"
    }
    return state !== null && state !== undefined && isOn(service) ? "On" : "Off"
}

/** Whether a service is on, as one of the three answers this file allows. */
function isOn(service) {
    if (!service) return false
    if (typeof service.enabled === "boolean") return service.enabled
    if (typeof service.powered === "boolean") return service.powered
    if (typeof service.active === "boolean") return service.active
    if (typeof service.on === "boolean") return service.on
    return false
}

/**
 * The tiles to draw, in the pack's order, skipping any the record does not name.
 *
 * The pack's order is a list of ids. An id this build has no tile for is dropped
 * rather than drawn blank -- a pack written for a newer shell must not put an empty
 * square in the control centre -- and a tile the pack omits is not drawn, because the
 * omitted tiles are exactly how a person trims the panel.
 */
function tiles(order, state) {
    var byId = Object.create(null)
    for (var i = 0; i < TILES.length; i++) byId[TILES[i].id] = TILES[i]
    var wanted = Array.isArray(order) && order.length ? order : TILES.map(function (t) { return t.id })
    var out = []
    for (var index = 0; index < wanted.length; index++) {
        var id = wanted[index]
        if (typeof id !== "string" || !byId[id]) continue
        var tile = byId[id]
        var service = state ? state[id] : null
        out.push({
            id: tile.id,
            glyph: tile.glyph,
            label: tile.label,
            detail: describe(tile, state),
            verb: tile.verb,
            // A tile that cannot act is drawn disabled rather than acting on a guess.
            enabled: availability(service) === "available",
            active: availability(service) === "available" && isOn(service)
        })
    }
    return out
}

/**
 * What a tile's verb does to a service that is already in a state.
 *
 * This is the half that is worth testing: pressing "mute" on a muted output must
 * unmute it, pressing "Wi-Fi" on a radio that is on but not connected must turn the
 * radio off (not try to connect), and pressing a tile whose service is unavailable
 * must answer nothing at all rather than a guess.
 */
function effect(verb, state) {
    if (typeof verb !== "string" || VERBS.indexOf(verb) < 0) return null
    var serviceOf = {
        "toggle-mute": "volume", "volume-up": "volume", "volume-down": "volume",
        "toggle-wifi": "wifi", "toggle-bluetooth": "bluetooth",
        "toggle-nightlight": "nightlight", "toggle-dnd": "dnd",
        "toggle-gamemode": "gamemode", "toggle-performance": "performance"
    }
    var key = serviceOf[verb]
    if (key !== undefined) {
        var service = state ? state[key] : null
        if (availability(service) !== "available") return null
        // Mute is its own bit: a volume of 40% that is muted unmutes to 40%, not to 0.
        if (verb === "toggle-mute") return { verb: verb, muted: !service.muted }
        var current = isOn(service)
        if (verb === "volume-up" || verb === "volume-down") return { verb: verb }
        return { verb: verb, on: !current }
    }
    // The rest open something or run a session action; they change no service state.
    return { verb: verb }
}

/** The detail line for a tile that shows a level rather than a switch. */
function level(service) {
    if (availability(service) !== "available") return null
    var value = numberOr(service.volume, -1)
    if (value < 0) return null
    return Math.min(1, Math.max(0, value))
}

/** A number, or the fallback for anything that is not a finite one. */
function numberOr(value, fallback) {
    if (typeof value === "number" && isFinite(value)) return value
    return fallback
}

/** A string with its control characters removed and its length bounded. */
function text(value) {
    if (typeof value !== "string") return ""
    return value.replace(/[\u0000-\u001f\u007f]/g, " ").trim().slice(0, 120)
}

/**
 * The DND summary: whether it is on, and why, so the tile can say something true when
 * it was switched on by a mode rather than by hand. `null` means nobody knows.
 */
function disturbance(state) {
    var dnd = state ? state.dnd : null
    if (availability(dnd) !== "available") return { known: false, on: false, reason: "Unknown" }
    var on = isOn(dnd)
    var reason = text(dnd && dnd.reason)
    return { known: true, on: on, reason: on ? (reason || "On") : "Off" }
}

/**
 * The brightness of the panel behind the tiles, from the pack.
 *
 * Bounded and with a floor, because a panel at 0% is an invisible panel and a value
 * that is not a number must not become one.
 */
function panelAlpha(value, fallback) {
    var number = numberOr(value, fallback)
    if (number === null || number === undefined) number = 0.85
    return Math.min(1, Math.max(PANEL_FLOOR, number))
}

//: The lowest a panel may go and still be a panel. Below this the controls are drawn
//: on whatever is behind them, which for a control centre is the desktop.
var PANEL_FLOOR = 0.55

if (typeof module !== "undefined" && module.exports) {
    module.exports = {
        VERBS: VERBS, TILES: TILES, PANEL_FLOOR: PANEL_FLOOR,
        availability: availability, describe: describe, isOn: isOn, tiles: tiles,
        effect: effect, level: level, numberOr: numberOr, text: text,
        disturbance: disturbance, panelAlpha: panelAlpha
    }
}
