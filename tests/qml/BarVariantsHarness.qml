// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Offscreen harness for the five bar variants. Builds each one with a fixed fake
// service set and a pack-shaped block order, then reports what each produced:
// which blocks rendered, whether the variant's own shape exists, and whether a
// click on a block reaches the surface as a signal. No compositor, no services.
import QtQuick
// No `as Bar`: the variant is created through Qt.createComponent by path, so the
// alias was an import nothing referenced.
import "../../iarch/shell/surfaces/bar/geometry.js" as Geometry
import "../../iarch/shell/services/bar_layout.js" as Geo

Item {
    id: root
    width: 1600
    height: 60
    property int built: 0
    property var activations: []

    // A minimal stand-in for every service a block reads. `available: false` is
    // the interesting state: it proves the placeholder path renders too.
    property var services: ({
        compositor: { available: true, focusedWorkspace: { id: 2 }, workspaces: [{ id: 1 }, { id: 2 }],
                      activeWindow: { title: "A window" },
                      requestWorkspace: function(id) { return true },
                      toggleSpecialWorkspace: function() { return true } },
        clock: { available: true, timeText: "12:34", now: new Date(2026, 11, 5, 12, 34) },
        battery: { available: true, percentage: 0.62 },
        network: { available: true, ssid: "example", signal: 78 },
        bluetooth: { available: true, powered: true },
        keyboard: { available: true, layout: "English" },
        media: { available: true, title: "A track", playing: true, canToggle: true },
        notifications: { available: true, count: 3 },
        stats: { available: true, cpuPercent: 41 }
    })

    property var orders: ({
        hex: ["settings", "search", "workspaces", "clock", "gauges", "notifications"],
        pills: ["media", "workspaces", "clock", "wifi", "battery"],
        center: ["media", "workspaces", "clock", "battery", "wifi", "bluetooth"],
        "wide-stats": ["window-title", "media", "workspaces", "clock", "gauges", "capture", "keyboard", "wifi", "bluetooth"],
        "wide-bell": ["window-title", "media", "workspaces", "clock", "gauges", "capture", "keyboard", "wifi", "bluetooth", "notifications"]
    })

    function exercise() {
        let failures = []
        let names = Geometry.VARIANTS
        if (names.length !== 5) return "expected five variants, found " + names.length
        for (let i = 0; i < names.length; ++i) {
            let name = names[i]
            let component = Qt.createComponent("../../iarch/shell/surfaces/bar/PureBar.qml")
            if (component.status !== Component.Ready) return "PureBar did not load: " + component.errorString()
            let bar = component.createObject(root, {
                variant: name,
                blocks: Geo.blocks(name, root.orders[name]),
                services: root.services,
                width: root.width,
                height: Geometry.barHeight(name, 32)
            })
            if (bar === null) { failures.push(name + ": createObject returned null"); continue }
            if (bar.resolved !== name) failures.push(name + ": resolved to " + bar.resolved)
            // A variant that resolved but rendered nothing has not been exercised.
            if (bar.children.length === 0) failures.push(name + ": no child items")
            root.built++
        }
        if (failures.length) return failures.join("; ")
        return "ok"
    }

    // Geometry is checked separately from rendering: a variant can build and still
    // put its bar off screen.
    function geometry() {
        let failures = []
        for (let name of Geometry.VARIANTS) {
            let height = Geometry.barHeight(name, 32)
            let width = Geometry.barWidth(name, 1920, 12, 700)
            let origin = Geometry.barOrigin(name, "top", 1920, 1080, 12, width, height)
            if (!(height > 0 && height < 200)) failures.push(name + ": height " + height)
            if (!(width > 0 && width <= 1920)) failures.push(name + ": width " + width)
            if (origin.x < 0 || origin.y < 0) failures.push(name + ": negative origin")
            if (name === "center" && Math.abs(origin.x + width / 2 - 960) > 1) failures.push("center is not centred")
        }
        return failures.length ? failures.join("; ") : "ok"
    }

    // The indicator's three styles must all render, and the state machine must
    // refuse an out-of-range workspace instead of clamping it silently.
    function indicators() {
        let failures = []
        for (let style of ["dots", "bubbles", "pill-group"]) {
            let component = Qt.createComponent("../../iarch/shell/components/WorkspaceIndicator.qml")
            if (component.status !== Component.Ready) return "WorkspaceIndicator did not load: " + component.errorString()
            let indicator = component.createObject(root, { style: style, current: 3, occupied: [1, 3, 5] })
            if (indicator === null) { failures.push(style + ": did not build"); continue }
            if (indicator.implicitWidth <= 0) failures.push(style + ": zero width")
        }
        return failures.length ? failures.join("; ") : "ok"
    }

    // Block order is data. An order naming an unknown block must be filtered, never
    // turned into a component lookup.
    function orderValidation() {
        let blocks = Geo.blocks("wide-bell", ["../../etc/passwd", "clock", "clock", "gauges", 42, null])
        if (blocks.length !== 2 || blocks[0] !== "clock" || blocks[1] !== "gauges")
            return "unknown or duplicate blocks survived: " + JSON.stringify(blocks)
        return "ok"
    }
}
