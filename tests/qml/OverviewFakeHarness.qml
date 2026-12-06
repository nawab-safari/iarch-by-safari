// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Offscreen harness for the workspace overview, driven by a fake compositor that
// records every request instead of performing one.
//
// The point is the argument lists. Task 9 asks that "dump" and "swap" produce the
// right calls and are tested with a fake; this harness is the fake, and the Python
// side asserts on the exact sequence it recorded.
import QtQuick
import "../../iarch/shell/surfaces/overview" as Overview

Item {
    id: root
    width: 1600
    height: 900

    //: Everything the overview asked the compositor to do, in order.
    property var calls: []
    property int focused: 0

    // A window model shaped like Quickshell's: address, title, class, workspace,
    // monitor. Nothing here is a real compositor object.
    property var windowModel: [
        { address: "0x1a2b", title: "Editor", workspace: { id: 1 }, monitor: { x: 0, y: 0, width: 1920, height: 1080 }, wayland: { appId: "code" } },
        { address: "0x3c4d", title: "Terminal", workspace: { id: 1 }, monitor: { x: 0, y: 0, width: 1920, height: 1080 }, wayland: { appId: "kitty" } },
        { address: "0x5e6f", title: "Browser", workspace: { id: 2 }, monitor: { x: 0, y: 0, width: 1920, height: 1080 }, wayland: { appId: "firefox" } }
    ]

    readonly property var monitor: ({ x: 0, y: 0, width: 1920, height: 1080 })

    QtObject {
        id: fake
        property bool available: true
        property var windows: root.windowModel
        property var monitors: [root.monitor]
        property var workspaces: [{ id: 1 }, { id: 2 }]
        property var focusedWorkspace: ({ id: 1 })
        property var activeWindow: null
        function record(name, value) { root.calls = root.calls.concat([{ call: name, value: value }]) }
        function requestWorkspace(id) { record("requestWorkspace", id); return true }
        function focusWindow(window) { record("focusWindow", window ? window.address : null); return true }
        function activateWorkspace(id) { record("activateWorkspace", id); return true }
        function toggleSpecialWorkspace() { record("toggleSpecialWorkspace", null); return true }
    }

    Overview.PureOverview {
        id: overview
        anchors.fill: parent
        compositor: fake
        variant: "grid-bordered"
        onActionRequested: function(dispatcher, window, workspace) {
            root.calls = root.calls.concat([{ call: dispatcher,
                                              value: window ? window.address : null,
                                              workspace: workspace }])
        }
    }

    function reset() { root.calls = [] }

    // 2. A left click on a window asks the compositor to focus it.
    function focusRequest() {
        reset()
        overview.activateWindow(root.windowModel[1])
        let call = root.calls[root.calls.length - 1]
        if (!call || call.call !== "focusWindow" || call.value !== "0x3c4d")
            return "focus request was " + JSON.stringify(root.calls)
        return "ok"
    }

    // 3. "Close" on a window that is not focused must focus it first: this version
    //    of the compositor has no address-targeted close.
    function closeUnfocusedWindow() {
        reset()
        overview.menuWindow = root.windowModel[2]
        overview.requestAction("close")
        let names = root.calls.map(function(entry) { return entry.call })
        if (names.join(",") !== "focus,close")
            return "close on an unfocused window produced " + JSON.stringify(names)
        return "ok"
    }

    // 4. Close on the focused window must not emit a redundant focus.
    function closeFocusedWindow() {
        reset()
        fake.activeWindow = root.windowModel[0]
        overview.menuWindow = root.windowModel[0]
        overview.requestAction("close")
        fake.activeWindow = null
        let names = root.calls.map(function(entry) { return entry.call })
        if (names.join(",") !== "close") return "close on the focused window produced " + JSON.stringify(names)
        return "ok"
    }

    // 5. "Dump to workspace" opens the chooser and, once a workspace is chosen,
    //    produces one move carrying that number.
    function dumpToWorkspace() {
        reset()
        overview.menuWindow = root.windowModel[1]
        overview.selected = 4
        overview.requestAction("dump-to")
        if (overview.chooserAction !== "dump-to") return "the chooser did not open for dump"
        overview.applyChooser(4)
        let move = root.calls.filter(function(entry) { return entry.call === "move" })
        if (move.length !== 1 || move[0].workspace !== 4)
            return "dump produced " + JSON.stringify(root.calls)
        return "ok"
    }

    // 6. A workspace outside 1..10 is refused rather than clamped.
    function refusesOutOfRange() {
        reset()
        overview.menuWindow = root.windowModel[1]
        overview.chooserAction = "dump-to"
        overview.selected = 11
        overview.applyChooser(11)
        let move = root.calls.filter(function(entry) { return entry.call === "move" })
        if (move.length !== 0) return "an out-of-range workspace was accepted"
        return "ok"
    }

    // 7. A window without a usable address is refused with a reason.
    function refusesUnknownWindow() {
        reset()
        overview.menuWindow = { title: "no address" }
        overview.requestAction("close")
        if (root.calls.length !== 1 || String(root.calls[0].call).indexOf("refused") !== 0)
            return "an addressless window produced " + JSON.stringify(root.calls)
        return "ok"
    }

    // 8. The indicator's keyboard step and the grid's selection agree, and a
    //    click on a tile asks for that workspace.
    function workspaceSelection() {
        reset()
        overview.selected = 3
        overview.move("right")
        if (overview.selected !== 4) return "right from 3 gave " + overview.selected
        overview.move("down")
        if (overview.selected !== 9) return "down from 4 gave " + overview.selected
        overview.activateWorkspace(7)
        let request = root.calls.filter(function(entry) { return entry.call === "requestWorkspace" })
        if (request.length !== 1 || request[0].value !== 7) return "activation produced " + JSON.stringify(root.calls)
        return "ok"
    }

    // 8b. "Swap with workspace N" is two moves in a fixed order: this window goes to
    //     N, then every window already on N comes here. The order matters -- once the
    //     first window has moved, focus has left the source workspace.
    function swapWithWorkspace() {
        reset()
        overview.menuWindow = root.windowModel[0]
        overview.selected = 2
        overview.requestAction("swap-with")
        if (overview.chooserAction !== "swap-with") return "the chooser did not open for swap"
        overview.applyChooser(2)
        let swaps = root.calls.filter(function(entry) { return entry.call === "swap" })
        if (swaps.length !== 1 || swaps[0].workspace !== 2)
            return "swap produced " + JSON.stringify(root.calls)
        return "ok"
    }

    // 9. Search filters windows by title and by class, case-insensitively.
    function searchFilters() {
        overview.query = "fire"
        if (overview.matches.length !== 1) return "title search matched " + overview.matches.length
        overview.query = "KITTY"
        if (overview.matches.length !== 1) return "class search matched " + overview.matches.length
        overview.query = ""
        if (overview.matches.length !== 0) return "an empty query still filtered"
        return "ok"
    }
}
