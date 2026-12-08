// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The left sidebar's local data: pictures, quotes and, on request, one local model.
//
// Inputs: the active surface, a helper path and the user's picture folder.
// Outputs: `pictures`, `quotes`, `assistantAvailable` and the assistant transcript.
// Every run is an argument list through `Process`; nothing is written and nothing
// is fetched. A scan happens only while the panel is visible, so a sidebar nobody
// opened costs nothing.
//
// The one network call in this file is the assistant's, and it goes to
// `127.0.0.1` through `shell_local_panels.py ask`, which refuses any other host.
// The prompt is passed as an argument to that helper, never through a shell.
//
// UNTESTED-LIVE: no panel has scanned a real folder on a session.
import QtQuick
import Quickshell.Io

QtObject {
    id: root
    property bool active: false
    property string helper: ""
    property string folder: ""
    property int pictureDepth: 2
    property var pictures: []
    property var quotes: []
    property string pictureError: ""
    property string quoteError: ""
    // Assistant state. `configured` is what the panel draws: a local model answered
    // once, or someone asked for one and it did not.
    property bool assistantAvailable: false
    property bool assistantSending: false
    property string assistantProvider: "Local"
    property string assistantModel: "llama3"
    property var history: []
    property string assistantError: ""
    signal assistantAnswered(string text)

    function refresh() {
        if (!active || !helper) return
        if (!scan.running) {
            scan.command = ["python3", helper, "pictures", "--json", "--depth", String(pictureDepth)]
            if (folder) scan.command = scan.command.concat(["--folder", folder])
            scan.running = true
        }
        if (!read.running) {
            read.command = ["python3", helper, "quote", "--json"]
            read.running = true
        }
    }

    onActiveChanged: refresh()

    function send(text) {
        if (!active || assistantSending || !text || String(text).trim().length === 0) return false
        if (String(text).length > 4000) { assistantError = "Prompt is too long"; return false }
        history = history.concat([{role: "user", text: String(text)}])
        assistantSending = true
        assistantError = ""
        ask.command = ["python3", helper, "ask", "--json", "--model", assistantModel, String(text)]
        ask.running = true
        return true
    }

    function clearHistory() { history = [] }

    // A helper that cannot be found is a panel that says so, not one that waits.
    property var scan: Process {
        id: scanProcess
        command: []
        stdout: StdioCollector { id: scanOut }
        stderr: StdioCollector { id: scanErr }
        onExited: function(code) {
            if (code !== 0) { root.pictureError = scanErr.text.slice(0, 300) || "Picture scan failed"; return }
            try {
                let value = JSON.parse(scanOut.text)
                if (!value || !Array.isArray(value.pictures)) throw new Error("bad shape")
                root.pictures = value.pictures
                root.pictureError = value.available === true ? "" : String(value.reason || "No pictures")
            } catch (e) { root.pictureError = "Picture scan returned an unreadable answer" }
        }
    }

    property var read: Process {
        id: quoteProcess
        command: []
        stdout: StdioCollector { id: quoteOut }
        stderr: StdioCollector { id: quoteErr }
        onExited: function(code) {
            if (code !== 0) { root.quoteError = quoteErr.text.slice(0, 300) || "Quote file unreadable"; root.quotes = []; return }
            try {
                let value = JSON.parse(quoteOut.text)
                if (!Array.isArray(value)) throw new Error("bad shape")
                root.quotes = value
                root.quoteError = ""
            } catch (e) { root.quoteError = "Quote file returned an unreadable answer"; root.quotes = [] }
        }
    }

    property var askProcess: Process {
        id: ask
        command: []
        stdout: StdioCollector { id: askOut }
        stderr: StdioCollector { id: askErr }
        onExited: function(code) {
            root.assistantSending = false
            if (code !== 0) {
                // The helper's own sentence says which of "no provider", "not JSON"
                // and "answer too large" happened; the panel repeats it rather than
                // inventing a generic failure.
                root.assistantAvailable = false
                root.assistantError = askErr.text.slice(0, 400) || "The local model did not answer"
                return
            }
            try {
                let value = JSON.parse(askOut.text)
                if (!value || typeof value.response !== "string") throw new Error("bad shape")
                root.assistantAvailable = true
                root.assistantError = ""
                root.history = root.history.concat([{role: "assistant", text: value.response.slice(0, 20000)}])
                root.assistantAnswered(value.response)
            } catch (e) {
                root.assistantAvailable = false
                root.assistantError = "The local model returned an unreadable answer"
            }
        }
    }
}
