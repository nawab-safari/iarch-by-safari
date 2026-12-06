// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Offscreen harness for both sidebars: they draw the rows their services justify, and a
// number nobody measured is never drawn as zero.
import QtQuick
import "../../iarch/shell/surfaces/sidebar" as Sidebar

Item {
    id: root
    width: 400
    height: 700

    property var requested: []

    Component { id: sidebarComponent; Sidebar.PureSidebar { } }

    function build(side, services, order) {
        let view = sidebarComponent.createObject(root, {
            width: 300,
            side: side,
            services: services || {},
            order: order || []
        })
        if (view === null) { requested = requested.concat(["build failed"]); return null }
        view.rowRequested.connect(function(id) { root.requested = root.requested.concat([id]) })
        return view
    }

    function services(overrides) {
        let base = {
            clock: { available: true, dateText: "Friday 5 December" },
            battery: { available: true, percentage: 0.62, charging: true, timeToFull: 1500 },
            network: { available: true, ssid: "Home" },
            audio: { available: true, volume: 0.35, muted: false },
            media: { available: true, title: "Track", artist: "Artist" },
            stats: { available: true, cpuPercent: 12.4, memoryFraction: 0.48 },
            brightness: { available: true, percent: 70 },
            bluetooth: { available: true, powered: true },
            todo: { available: true, items: [{ text: "Write report", done: false }] },
            timer: { available: true, remaining: 95, running: true }
        }
        if (overrides) for (let key in overrides) base[key] = overrides[key]
        return base
    }

    // 1. The right sidebar has one row per group, in the order the pack gives.
    function rightRows() {
        let view = build("right", services(), [])
        if (view === null) return "the sidebar did not build"
        if (view.rows.length !== 7) return "drew " + view.rows.length + " rows, expected 7"
        let groups = view.rows.map(function (r) { return r.group })
        let heading = view.heading
        view.destroy()
        if (groups[0] !== "Power") return "the first row was " + groups[0]
        if (heading !== "System status") return "the heading was " + heading
        return "ok"
    }

    // 2. The left sidebar shows the day, and its heading differs.
    function leftRows() {
        let view = build("left", services(), [])
        if (view === null) return "the sidebar did not build"
        let groups = view.rows.map(function (r) { return r.group })
        let heading = view.heading
        view.destroy()
        if (groups[0] !== "Today") return "the first group was " + groups[0]
        if (heading !== "Today") return "the heading was " + heading
        if (groups.indexOf("Power") >= 0) return "the left sidebar drew a battery row"
        return "ok"
    }

    // 3. A number nobody measured is "Unavailable", never 0%.
    function unknownIsNotZero() {
        let view = build("right", services({ stats: { available: true, cpuPercent: -1 }, battery: {} }), [])
        if (view === null) return "the sidebar did not build"
        let byGroup = {}
        view.rows.forEach(function (r) { byGroup[r.group] = r.detail })
        view.destroy()
        if (byGroup["System"] !== "Unavailable") return "system said " + byGroup["System"]
        if (byGroup["Power"] !== "Unavailable") return "power said " + byGroup["Power"]
        return "ok"
    }

    // 4. Unknown, off and unavailable are three different words.
    function threeStatesStayThreeWords() {
        let view = build("right", services({
            bluetooth: { available: true, stateAvailable: false, powered: true },
            network: { available: false }
        }), [])
        if (view === null) return "the sidebar did not build"
        let byGroup = {}
        view.rows.forEach(function (r) { byGroup[r.group] = r.detail })
        view.destroy()
        if (byGroup["Bluetooth"] !== "Unknown") return "bluetooth said " + byGroup["Bluetooth"]
        if (byGroup["Network"] !== "Unavailable") return "network said " + byGroup["Network"]
        return "ok"
    }

    // 5. The pack's order is honoured, and an unknown group id is dropped.
    function packOrderAndUnknownGroups() {
        let view = build("right", services(), ["bluetooth", "hologram", "battery"])
        if (view === null) return "the sidebar did not build"
        let groups = view.rows.map(function (r) { return r.group })
        view.destroy()
        if (groups.join(",") !== "Bluetooth,Power") return "drew " + groups.join(",")
        return "ok"
    }

    // 6. A missing service still draws its row, saying "Unavailable".
    //
    // This was written the other way round first -- expecting an empty service map to
    // draw nothing -- and the answer of seven "Unavailable" rows is the better one: a row
    // that disappears is a row a person looks for and cannot find, and they cannot tell
    // whether the sidebar is broken or the battery is. What must not happen is a row
    // drawn with a plausible number in it, and that is what this checks.
    function missingServicesStillSayUnavailable() {
        let view = build("right", {}, [])
        if (view === null) return "the sidebar did not build"
        let rows = view.rows
        let anyNumber = rows.filter(function (r) { return /[0-9]/.test(String(r.detail)) })
        // "Nothing playing" is media's own honest word for an absent player, not a
        // number dressed up as a measurement; the rule is about numbers.
        let allUnavailable = rows.every(function (r) {
            let detail = String(r.detail)
            return detail === "Unavailable" || detail === "Nothing playing"
        })
        view.destroy()
        if (rows.length === 0) return "an empty service map drew nothing at all"
        if (!allUnavailable) return "a missing service drew: " + rows.map(function (r) { return r.detail }).join(" | ")
        if (anyNumber.length) return "a missing service drew a number"
        return "ok"
    }

    // 7. A muted output says "Muted", not 0%.
    function mutedIsNotZero() {
        let view = build("right", services({ audio: { available: true, volume: 0, muted: true } }), [])
        if (view === null) return "the sidebar did not build"
        let byGroup = {}
        view.rows.forEach(function (r) { byGroup[r.group] = r.detail })
        view.destroy()
        if (byGroup["Sound"] !== "Muted") return "sound said " + byGroup["Sound"]
        return "ok"
    }
}
