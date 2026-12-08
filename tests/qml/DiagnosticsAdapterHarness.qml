// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The adapter that runs `iarch-anim` and `iarch-doctor`, driven through the Process
// stub so the reply handling can be tested without either tool installed.
import QtQuick
import "../../iarch/shell/services" as Services

Item {
    id: root

    Component { id: adapterComponent; Services.Diagnostics { timeoutMs: 5000 } }

    function make() { return adapterComponent.createObject(root) }

    // The stub process, so a test can hand the adapter a reply the way a real exit would.
    function stub(adapter) { return adapter.worker }

    function reply(adapter, body, exitCode) {
        let process = adapter.worker
        process.stdout.text = body
        adapter.reading = true
        process.exited(exitCode === undefined ? 0 : exitCode, 0)
    }

    // A reply is accepted whatever the exit code, because `iarch-doctor` exits 1 when it
    // finds something -- and a finding is the answer, not a failure.
    function findingWithExitOne() {
        let adapter = make()
        if (adapter === null) return "the adapter did not build"
        adapter.ask("shell")
        reply(adapter, JSON.stringify({violations: ["both engines are running"]}), 1)
        let report = adapter.report
        let available = adapter.available
        let error = adapter.error
        adapter.destroy()
        if (!available) return "a real finding was thrown away because the exit code was 1"
        if (!report || !report.violations) return "the finding was not parsed"
        if (error.indexOf("finding") < 0) return "the exit code was not explained: " + error
        return "ok"
    }

    // A non-zero exit with no JSON is a failure, and it says which.
    function exitOneWithoutJson() {
        let adapter = make()
        adapter.ask("shell")
        reply(adapter, "", 1)
        let available = adapter.available
        let error = adapter.error
        adapter.destroy()
        if (available) return "an empty answer counted as available"
        if (error.indexOf("1") < 0) return "the exit code was not named: " + error
        return "ok"
    }

    // Garbage on stdout must not be kept as a report.
    function garbageIsNotAnAnswer() {
        let adapter = make()
        adapter.ask("motion")
        reply(adapter, "Error: no such subcommand\nUsage: iarch-anim ...", 2)
        let report = adapter.report
        let error = adapter.error
        adapter.destroy()
        if (report !== null) return "usage text was kept as a report"
        if (error.length === 0) return "nothing explained the absence"
        return "ok"
    }

    // A failed second attempt must not leave the first answer on screen.
    function aStaleAnswerIsCleared() {
        let adapter = make()
        adapter.ask("motion")
        reply(adapter, JSON.stringify({effective: {label: "Smooth"}}), 0)
        if (!adapter.available) return "a good answer was refused"
        adapter.ask("motion")
        if (adapter.report !== null) return "asking again kept the old answer on screen"
        reply(adapter, "not json", 0)
        let available = adapter.available
        adapter.destroy()
        if (available) return "a failed second ask still reported the old answer"
        return "ok"
    }

    // Only the two subjects this overlay understands are runnable.
    function unknownSubjectIsRefused() {
        let adapter = make()
        let asked = adapter.ask("notify")
        let error = adapter.error
        adapter.destroy()
        if (asked) return "the adapter agreed to run an unknown subcommand"
        if (error.indexOf("notify") < 0) return "refused without saying which: " + error
        return "ok"
    }

    // The commands are argument lists, never shell strings, and name the tools directly.
    function commandsAreArgumentLists() {
        let adapter = make()
        let commands = adapter.commands
        adapter.destroy()
        let motion = commands.motion
        let shell = commands.shell
        if (motion[0] !== "iarch-anim" || shell[0] !== "iarch-doctor") return "the wrong tools are run"
        if (motion.indexOf("--json") < 0 || shell.indexOf("--json") < 0) return "the JSON form is not requested"
        return "ok"
    }

    // A second ask while one is in flight is refused rather than queued: two answers
    // arriving out of order would leave the older one on screen.
    function oneAtATime() {
        let adapter = make()
        adapter.ask("motion")
        let second = adapter.ask("shell")
        adapter.destroy()
        if (second) return "a second ask was accepted while one was in flight"
        return "ok"
    }
}
