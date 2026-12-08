// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Runs `iarch-cheatsheet --json` on demand and keeps the last parsed map.
//
// Inputs: `open()` from the `iarch.shortcuts` IPC handler, or from the keybind that
// already runs `iarch-cheatsheet`. Outputs: `map` (the parsed answer, or null when
// there is none), `available`, `error`, `reading`.
//
// The overlay draws what this hands it, and what this hands it is the terminal
// overlay's own `--json` answer rather than a second reading of the record: there is
// one merged map, rendered for the compositor and printed for both overlays, so the
// glass and the terminal cannot disagree about what a key does.
//
// Nothing is polled. The map is read when someone asks, and `map` is null until then,
// which the surface draws as "not read yet" rather than as an empty cheatsheet.
// UNTESTED-LIVE: no key has opened it on a session.
import QtQuick
import Quickshell.Io

QtObject {
    id: root
    property var map: null
    property bool reading: false
    property bool available: false
    property string error: ""
    property int timeoutMs: 8000
    // Whether the overlay is open. It is the window's own state, not a second copy of
    // `map !== null`, because a map can be kept while the overlay is closed.
    property bool open: false

    readonly property var command: ["iarch-cheatsheet", "--json"]

    function ask() {
        if (root.reading) return false
        root.reading = true
        root.error = ""
        timeout.stop()
        worker.command = root.command
        timeout.start()
        worker.running = true
        return true
    }

    function openOverlay() {
        root.open = true
        if (root.map !== null) return true
        return root.ask()
    }

    function close() {
        if (!root.open) return false
        root.open = false
        return true
    }

    function accept(text, exitCode) {
        let parsed = null
        let trimmed = typeof text === "string" ? text.trim() : ""
        if (trimmed.length > 0) {
            try { parsed = JSON.parse(trimmed) } catch (failure) { parsed = null }
        }
        if (parsed !== null && typeof parsed === "object" && Array.isArray(parsed.categories)) {
            root.map = parsed
            root.available = true
            root.error = exitCode === 0 ? "" : "The map was reported with exit " + exitCode
            return
        }
        // No map is not an empty map: an empty cheatsheet and a failed read look the
        // same on screen and mean opposite things.
        root.map = null
        root.available = false
        root.error = exitCode !== 0 ? "iarch-cheatsheet exited " + exitCode + " without a map"
                                    : "iarch-cheatsheet printed no map"
    }

    property Timer timeout: Timer {
        interval: root.timeoutMs
        onTriggered: {
            if (!root.reading) return
            root.reading = false
            root.map = null
            root.available = false
            root.error = "iarch-cheatsheet did not answer in time"
            if (worker.running) worker.running = false
        }
    }

    property var ipc: IpcHandler {
        target: "iarch.shortcuts"
        function show(): bool { return root.openOverlay() }
        function hide(): bool { return root.close() }
        function toggle(): bool { return root.open ? root.close() : root.openOverlay() }
        function reload(): bool { return root.ask() }
        function status(): string {
            if (root.reading) return "reading"
            if (root.map === null) return root.error.length > 0 ? "unavailable: " + root.error : "idle"
            return (root.open ? "open" : "closed") + ": " + (root.map.count || 0) + " shortcuts"
        }
    }

    property var worker: Process {
        id: worker
        stdout: StdioCollector { id: output }
        stderr: StdioCollector { id: errors }
        onExited: function (exitCode, exitStatus) {
            if (!root.reading) return
            root.reading = false
            timeout.stop()
            if (exitStatus !== 0) {
                root.map = null
                root.available = false
                root.error = "iarch-cheatsheet could not be run"
                return
            }
            root.accept(output.text, exitCode)
        }
    }
}
