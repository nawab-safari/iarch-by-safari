// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Runs `iarch-anim current --json` and `iarch-doctor shell --json` on demand and keeps
// the last parsed answer.
//
// Inputs: `ask(subject)` where subject is "motion" or "shell", called from the
// `iarch.diagnostics` IPC handler. Outputs: `report` (the parsed answer, or null when
// there is none), `available`, `error`, `reading`, `shownAt` and `lifetimeMs` so the
// window can withdraw itself, and `dismiss()`.
//
// Two things this file is careful about, because both are how a diagnostics view lies:
//
//   1. **A non-zero exit is not a crash.** `iarch-doctor shell --json` exits 1 when it
//      finds something to report -- that is a finding, not a failure -- so the answer is
//      parsed whenever stdout holds JSON, and the exit code only decides what to say
//      when there is no JSON at all.
//   2. **No answer is not an answer.** If the command is missing, times out or prints
//      something that is not JSON, `report` stays null and the overlay draws `unknown`.
//      It never keeps the previous answer as if it were current.
//
// Shell adapter: it is the only file in `surfaces/diagnostics/` that runs anything, and
// it lives here rather than there so the surface stays pure. UNTESTED-LIVE.
import QtQuick
import Quickshell.Io

QtObject {
    id: root
    property string subject: ""
    property var report: null
    property bool reading: false
    property bool available: false
    property string error: ""
    // Which command answered, so a late reply for the other one is discarded.
    property int generation: 0
    property int timeoutMs: 8000

    // The CLI entry points, in the repository's own order.
    readonly property var commands: ({
        motion: ["iarch-anim", "current", "--json"],
        shell: ["iarch-doctor", "shell", "--json"]
    })

    function ask(which) {
        if (!root.commands.hasOwnProperty(which)) {
            root.error = "Unknown subject " + which
            return false
        }
        if (root.reading) return false
        root.subject = which
        root.report = null
        root.available = false
        root.error = ""
        root.reading = true
        root.generation += 1
        let request = root.generation
        // `StdioCollector.text` is read-only and readonly until the stream ends, so
        // there is nothing to clear: the collector for this run is only ever read after
        // the process exits, which is what `waitForEnd` guarantees.
        worker.command = root.commands[which]
        timeout.stop()
        timeout.start()
        worker.running = true
        return true
    }

    function abort() {
        root.reading = false
        timeout.stop()
        worker.running = false
        root.generation += 1
    }

    property Timer timeout: Timer {
        interval: root.timeoutMs
        onTriggered: {
            if (!root.reading) return
            root.reading = false
            root.available = false
            root.report = null
            root.error = root.subject === "motion" ? "iarch-anim did not answer in time"
                                                   : "iarch-doctor did not answer in time"
            if (worker.running) worker.running = false
        }
    }

    // A reply is parsed whenever stdout is JSON, whatever the exit code; the code only
    // supplies the wording when it is not.
    function accept(text, exitCode) {
        let parsed = null
        let trimmed = typeof text === "string" ? text.trim() : ""
        if (trimmed.length > 0) {
            try { parsed = JSON.parse(trimmed) } catch (failure) { parsed = null }
        }
        if (parsed !== null && typeof parsed === "object") {
            root.report = parsed
            root.shownAt = Date.now()
            root.available = true
            root.error = exitCode === 0 ? "" : "Reported a finding (exit " + exitCode + ")"
            return
        }
        root.report = null
        root.available = false
        if (exitCode !== 0) root.error = "The command exited " + exitCode + " without an answer"
        else root.error = "The command printed no answer"
    }

    // How long the answer stays on screen. A report that stays becomes part of the
    // desktop, and part of the desktop stops being read.
    property int lifetimeMs: 12000
    property double shownAt: 0

    // From the shell vocabulary, not a shell string: `quickshell ipc call iarch.diagnostics`
    // reaches this. `status` answers with what is on screen so a script can wait.
    property var ipc: IpcHandler {
        target: "iarch.diagnostics"
        function motion(): bool { return root.ask("motion") }
        function shell(): bool { return root.ask("shell") }
        function dismiss(): bool { return root.dismiss() }
        function status(): string {
            if (root.reading) return "asking"
            if (root.report === null) return root.error.length > 0 ? "unavailable: " + root.error : "idle"
            return "showing: " + root.subject
        }
    }

    // Clears the answer, which is what closes the window. Not `abort()`: a dismissal is
    // a completed answer, and a late reply must not reopen it.
    function dismiss() {
        if (root.report === null && !root.reading) return false
        root.generation += 1
        root.reading = false
        root.report = null
        root.available = false
        timeout.stop()
        if (worker.running) worker.running = false
        return true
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
                root.report = null
                root.available = false
                root.error = "The command could not be run"
                return
            }
            root.accept(output.text, exitCode)
        }
    }
}
