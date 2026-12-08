// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Offscreen harness for the dock: it fits the screen it is given, a press names an
// application, and a press in the gap names nothing.
import QtQuick
import "../../iarch/shell/surfaces/dock" as Dock
import "../../iarch/shell/surfaces/dock/dock_geometry.js" as Geometry

Item {
    id: root
    width: 1200
    height: 200

    property var activated: []
    property var menus: []

    Component { id: dockComponent; Dock.PureDock { } }

    function build(apps, screenWidth) {
        let view = dockComponent.createObject(root, {
            apps: apps || [],
            iconSize: 40,
            gap: 8,
            screenWidth: screenWidth || 1920
        })
        if (view === null) { activated = activated.concat(["build failed"]); return null }
        view.activated.connect(function(id) { root.activated = root.activated.concat([id]) })
        view.menuRequested.connect(function(id, x, y) { root.menus = root.menus.concat([id + "@" + x]) })
        return view
    }

    function apps(n) {
        let out = []
        for (let i = 0; i < n; i++) out.push({ id: "app" + i, name: "App " + i, running: i % 2 === 0 })
        return out
    }

    // 1. The dock is never wider than the screen that holds it.
    function fitsTheScreen() {
        let view = build(apps(40), 320)
        if (view === null) return "the dock did not build"
        let width = view.implicitWidth
        let count = view.count
        view.destroy()
        if (width > 320) return "the dock was " + width + " wide on a 320px screen"
        if (count >= 40) return "the dock drew all 40 icons on a 320px screen"
        if (count < 1) return "the dock drew no icons at all on a 320px screen"
        return "ok"
    }

    // 2. A wide screen still stops at the ceiling, because a dock is not a launcher.
    function stopsAtTheCeiling() {
        let view = build(apps(40), 4000)
        if (view === null) return "the dock did not build"
        let count = view.count
        view.destroy()
        if (count !== Geometry.MAX_ICONS) return "drew " + count + ", expected the ceiling"
        return "ok"
    }

    // 3. Every icon has a slot, and the slots do not overlap.
    function slotsDoNotOverlap() {
        let view = build(apps(6), 1920)
        if (view === null) return "the dock did not build"
        let slots = view.slots
        view.destroy()
        if (slots.length !== 6) return "got " + slots.length + " slots for 6 icons"
        for (let i = 1; i < slots.length; i++) {
            let prevEnd = slots[i - 1].x + slots[i - 1].width
            if (slots[i].x < prevEnd) return "slot " + i + " starts at " + slots[i].x + " before " + prevEnd
        }
        return "ok"
    }

    // 4. A press on an icon names it; a press in a gap names nothing.
    function hitTesting() {
        let view = build(apps(3), 1920)
        if (view === null) return "the dock did not build"
        // The dock handles clicks by hit-testing, so the rule under it is what matters.
        let slots = view.slots
        let onIcon = Geometry.hitTest(slots, slots[1].x + 4)
        let inGap = Geometry.hitTest(slots, slots[1].x + slots[1].width + 2)
        view.destroy()
        if (onIcon !== 1) return "a press on icon 1 answered " + onIcon
        if (inGap !== -1) return "a press in the gap answered " + inGap
        return "ok"
    }

    // 5. An empty dock is empty, not a floating pill with nothing in it.
    function emptyDockIsEmpty() {
        let view = build([], 1920)
        if (view === null) return "the dock did not build"
        let count = view.count
        let shown = view.shown.length
        view.destroy()
        if (count !== 0 || shown !== 0) return "an empty dock reported " + count + "/" + shown
        return "ok"
    }

    // 6. The indicator never draws "open" as "closed".
    function runningAlwaysShowsADot() {
        let noCount = Geometry.indicator({ running: true })
        let withCount = Geometry.indicator({ windows: 7 })
        let closed = Geometry.indicator({ running: false })
        if (!noCount.running || noCount.dots < 1) return "running with no count drew nothing"
        if (!withCount.running || withCount.dots !== 3) return "seven windows drew " + withCount.dots + " dots"
        if (closed.running || closed.dots !== 0) return "a closed app drew an indicator"
        return "ok"
    }

    // 7. A record with no id is not pressable, so the dock cannot launch "".
    function noIdIsNotPressable() {
        if (Geometry.press({}) !== null) return "a record with no id was pressable"
        if (Geometry.press({ id: "   " }) !== null) return "a blank id was pressable"
        if (Geometry.press(null) !== null) return "null was pressable"
        return "ok"
    }
}
