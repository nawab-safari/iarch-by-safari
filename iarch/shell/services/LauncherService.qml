// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Serialized local application search and explicit activation. The helper
// receives bounded JSON over stdin, never a shell command. UNTESTED-LIVE.
import QtQuick
import Quickshell.Io

QtObject {
    id: root
    property bool active: false
    property string helper: ""
    property string query: ""
    property bool available: false
    property bool busy: false
    property string error: ""
    property var results: []
    property var pending: ({})
    property bool refreshPending: false
    property int requestId: 0
    signal launched(string id)
    // Routing, emoji and URL building all go through the same helper, so there is
    // one protocol and one timeout rather than three ways to run a child process.
    signal routed(var result)
    signal emojiFound(var result)
    signal urlBuilt(var result)
    signal clipboardFound(var result)
    property var pendingRoute: null
    function search(value) {
        if (!active || typeof value !== "string" || value.length > 128) return false
        query = value
        refreshPending = true
        debounce.restart()
        return true
    }
    function refresh() {
        if (!active || !refreshPending || busy || worker.running || !helper) return false
        refreshPending = false
        return request({action: "desktop-search", query: query})
    }
    function request(value) {
        if (!active || !helper || busy || worker.running) return false
        pending = value
        requestId += 1
        busy = true
        timeout.restart()
        worker.command = ["python3", helper]
        worker.stdinEnabled = true
        worker.running = true
        return true
    }
    // Classify a query. `commands` is the closed list of `>` verbs, so a word this
    // build does not have cannot reach a dispatcher.
    function route(value, commands, engine) {
        if (!active || typeof value !== "string" || value.length > 256) return false
        pendingRoute = { query: value, commands: Array.isArray(commands) ? commands.slice(0, 32) : [],
                         engine: typeof engine === "string" ? engine : "" }
        return request({ action: "route", query: pendingRoute.query,
                         commands: pendingRoute.commands, engine: pendingRoute.engine })
    }
    function emoji(value) {
        if (!active || typeof value !== "string" || value.length > 32) return false
        return request({ action: "emoji", query: value, limit: 24 })
    }
    function clipboard(query) {
        if (typeof query !== "string" || query.length > 120) return false
        return request({ action: "clipboard-list", query: query })
    }
    function buildUrl(template, value) {
        if (typeof template !== "string" || typeof value !== "string" || value.length > 256) return false
        return request({ action: "web-url", template: template, query: value })
    }
    function launch(id) {
        if (typeof id !== "string" || !results.some(function(item) { return item.id === id })) return false
        return request({action: "desktop-launch", id: id})
    }
    function resume() {
        if (active && refreshPending) Qt.callLater(root.refresh)
    }
    onActiveChanged: {
        if (active) search(query)
        else { debounce.stop(); refreshPending = false; results = []; available = false }
    }
    property Timer debounce: Timer { interval: 180; onTriggered: root.refresh() }
    property Timer timeout: Timer {
        interval: 15000
        onTriggered: {
            if (!root.busy) return
            root.busy = false; root.available = false; root.error = "Launcher helper timed out"
            worker.running = false
            root.resume()
        }
    }
    property var process: Process {
        id: worker
        stdout: StdioCollector { id: output }
        stderr: StdioCollector { id: errors }
        onStarted: { write(JSON.stringify(root.pending)); stdinEnabled = false }
        onRunningChanged: if (!running) {
            if (!root.busy) { root.resume(); return }
            let id = root.requestId
            Qt.callLater(function() {
                if (worker.running || !root.busy || root.requestId !== id) return
                timeout.stop(); root.busy = false; root.available = false
                root.error = "Launcher helper could not start"
                root.resume()
            })
        }
        onExited: function(exitCode, exitStatus) {
            if (!root.busy) return
            timeout.stop(); root.busy = false
            if (exitCode !== 0 || exitStatus !== 0) {
                root.available = false; root.error = errors.text.slice(0, 500) || "Launcher helper failed"
                root.resume(); return
            }
            try {
                if (output.text.length > 1048576) throw new Error("response too large")
                let data = JSON.parse(output.text)
                if (root.pending.action === "desktop-search") {
                    if (!data || !Array.isArray(data.results) || data.results.length > 100 ||
                        !data.results.every(function(item) { return item && typeof item.id === "string" && item.id.length <= 250 && typeof item.name === "string" && item.name.length <= 200 })) throw new Error("invalid results")
                    if (root.active && root.pending.query === root.query) {
                        root.results = data.results; root.available = true; root.error = ""
                    }
                } else if (root.pending.action === "desktop-launch") {
                    if (!data || data.requested !== true || data.id !== root.pending.id) throw new Error("invalid activation")
                    root.error = ""; root.launched(data.id)
                } else if (root.pending.action === "route") {
                    if (!data || typeof data.mode !== "string" || typeof data.argument !== "string" ||
                        typeof data.label !== "string") throw new Error("invalid route")
                    root.error = ""; root.routed(data)
                } else if (root.pending.action === "emoji") {
                    if (!data || !Array.isArray(data.results) || data.results.length > 50 ||
                        !data.results.every(function(item) { return item && typeof item.char === "string" &&
                            typeof item.name === "string" && item.char.length <= 8 })) throw new Error("invalid emoji")
                    root.error = ""; root.emojiFound(data.results)
                } else if (root.pending.action === "clipboard-list") {
                    if (!data || typeof data.available !== "boolean" || !Array.isArray(data.entries) ||
                        data.entries.length > 200 || !data.entries.every(function(entry) {
                            return entry && typeof entry.id === "string" && entry.id.length <= 30 &&
                                   typeof entry.preview === "string" && entry.preview.length <= 120 }))
                        throw new Error("invalid clipboard listing")
                    root.error = ""; root.clipboardFound(data)
                } else if (root.pending.action === "web-url") {
                    if (!data || typeof data.url !== "string" || data.url.length > 2048 ||
                        data.url.indexOf("https://") !== 0) throw new Error("invalid url")
                    root.error = ""; root.urlBuilt(data.url)
                }
            } catch (e) { root.available = false; root.error = "Invalid launcher response" }
            root.resume()
        }
    }
}
