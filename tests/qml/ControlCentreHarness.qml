// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Offscreen harness for the control centre: the tiles reflect the services it is
// handed, a disabled tile cannot be pressed, and no verb outside the adapter's list
// is ever reachable from the surface.
import QtQuick
import "../../iarch/shell/surfaces/control" as Control
import "../../iarch/shell/surfaces/control/control_centre.js" as Centre

Item {
    id: root
    width: 460
    height: 700

    property var pressed: []
    property var notifications: []

    Component { id: panelComponent; Control.PureControlCentre { } }

    function build(services, allowed, order) {
        let view = panelComponent.createObject(root, {
            width: 420,
            panel: { services: services || {}, notifications: null, order: order || [] },
            allowedVerbs: allowed || Centre.VERBS,
            columns: 2
        })
        if (view === null) { pressed = pressed.concat(["build failed"]); return null }
        view.verbRequested.connect(function(verb) { root.pressed = root.pressed.concat([verb]) })
        return view
    }

    // A service map with one of each kind, so every tile has something to draw.
    function services(overrides) {
        let base = {
            volume: { available: true, volume: 0.4, muted: false },
            wifi: { available: true, enabled: true, ssid: "Home" },
            bluetooth: { available: true, powered: false },
            nightlight: { available: false },
            dnd: { available: true, on: false },
            gamemode: { available: true, active: false }
        }
        if (overrides) for (let key in overrides) base[key] = overrides[key]
        return base
    }

    // 1. Every tile is drawn, in the pack's order, and nothing blank appears.
    function tilesMatchTheServices() {
        let view = build(services(), null, [])
        if (view === null) return "the panel did not build"
        if (view.tiles.length !== 6) return "drew " + view.tiles.length + " tiles, expected 6"
        let ids = view.tiles.map(function (t) { return t.id })
        if (ids.join(",") !== "volume,wifi,bluetooth,nightlight,dnd,gamemode") {
            return "tile order was " + ids.join(",")
        }
        view.destroy()
        return "ok"
    }

    // 2. The pack's order is honoured and an id this build has no tile for is dropped
    //    rather than drawn as an empty square.
    function packOrderAndUnknownIds() {
        let view = build(services(), null, ["wifi", "made-up", "volume"])
        if (view === null) return "the panel did not build"
        let ids = view.tiles.map(function (t) { return t.id })
        view.destroy()
        if (ids.join(",") !== "wifi,volume") return "drew " + ids.join(",")
        return "ok"
    }

    // 3. Unknown and off are different words on screen.
    function unknownIsNotOff() {
        let view = build(services({
            bluetooth: { available: true, stateAvailable: false, powered: true },
            nightlight: { available: false }
        }), null, [])
        if (view === null) return "the panel did not build"
        let byId = {}
        view.tiles.forEach(function (t) { byId[t.id] = t })
        view.destroy()
        if (byId.bluetooth.detail !== "Unknown") return "bluetooth said " + byId.bluetooth.detail
        if (byId.bluetooth.enabled) return "an unknown service was drawn pressable"
        if (byId.nightlight.detail !== "Not available") return "nightlight said " + byId.nightlight.detail
        if (byId.volume.detail !== "40%") return "volume said " + byId.volume.detail
        return "ok"
    }

    // 4. A tile whose verb the adapter does not accept is not pressable.
    function aVerbOutsideTheAllowlistCannotBePressed() {
        let view = build(services(), ["open-settings"], [])
        if (view === null) return "the panel did not build"
        let accepted = view.canRun("toggle-wifi")
        let refused = view.canRun("rm -rf /")
        let empty = view.canRun("open-settings")
        view.destroy()
        if (accepted) return "the panel accepted a verb the adapter never listed"
        if (refused) return "the panel accepted an invented verb"
        if (!empty) return "the panel refused a verb the adapter does list"
        return "ok"
    }

    // 5. No allowlist at all means nothing is pressable, which is the honest state of
    //    a build with no IPC rather than a set of buttons that do nothing.
    function noAllowlistMeansNoButtons() {
        let view = panelComponent.createObject(root, {
            width: 420,
            panel: { services: services(), notifications: null, order: [] },
            allowedVerbs: []
        })
        if (view === null) return "the panel did not build"
        let any = view.tiles.some(function (t) { return view.canRun(t.verb) })
        view.destroy()
        if (any) return "a tile was pressable with no allowlist"
        return "ok"
    }

    // 6. Do not disturb says why it is on, so a mode cannot silently mute a person.
    function dndExplainsItself() {
        let view = build(services({ dnd: { available: true, on: true, reason: "Game mode" } }), null, [])
        if (view === null) return "the panel did not build"
        if (!view.dnd.known || !view.dnd.on) return "dnd was not reported on"
        if (view.dnd.reason !== "Game mode") return "dnd reason was " + view.dnd.reason
        view.destroy()
        let unknown = build(services({ dnd: null }), null, [])
        if (unknown.dnd.known) return "a missing dnd service was claimed known"
        if (unknown.dnd.reason !== "Unknown") return "a missing dnd service said " + unknown.dnd.reason
        unknown.destroy()
        return "ok"
    }

    // 7. The panel cannot be made invisible by a pack that asks for 0 alpha.
    function panelAlphaHasAFloor() {
        let view = panelComponent.createObject(root, {
            width: 420, panelAlpha: 0, panel: { services: services(), notifications: null, order: [] }
        })
        if (view === null) return "the panel did not build"
        let alpha = view.sheetAlpha
        view.destroy()
        if (alpha < 0.55) return "the panel went to alpha " + alpha
        if (alpha > 1) return "the panel went to alpha " + alpha
        return "ok"
    }
}
