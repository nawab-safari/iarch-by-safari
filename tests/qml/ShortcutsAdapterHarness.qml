// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The adapter that runs `iarch-cheatsheet --json`, driven through the Process stub so
// the reply handling is tested without the tool installed.
import QtQuick
import "../../iarch/shell/services" as Services

Item {
    id: root

    Component { id: adapterComponent; Services.Shortcuts { timeoutMs: 5000 } }

    function make() { return adapterComponent.createObject(root) }

    function reply(adapter, body, exitCode) {
        let process = adapter.worker
        process.stdout.text = body
        adapter.reading = true
        process.exited(exitCode === undefined ? 0 : exitCode, 0)
    }

    function answer() {
        return JSON.stringify({
            query: "", terms: [], count: 1,
            categories: [{ category: "Applications", rows: [
                { id: "applications.terminal", keys: "SUPER + RETURN",
                  description: "Terminal", category: "Applications", bound: true }] }]
        })
    }

    // 1. A real map is parsed, and the status says how many shortcuts it holds.
    function aMapIsParsed() {
        let adapter = make()
        adapter.openOverlay()
        reply(adapter, answer(), 0)
        let map = adapter.map
        let status = adapter.ipc.status()
        adapter.destroy()
        if (!map) return "the map was not parsed"
        if (map.count !== 1) return "the count was " + map.count
        if (status.indexOf("1 shortcut") < 0) return "the status was " + status
        return "ok"
    }

    // 2. An empty cheatsheet and a failed read are not the same thing.
    function aFailedReadIsNotAnEmptyMap() {
        let adapter = make()
        adapter.openOverlay()
        reply(adapter, "", 2)
        let map = adapter.map
        let error = adapter.error
        adapter.destroy()
        if (map !== null) return "a failed read produced a map"
        if (error.indexOf("2") < 0) return "the exit code was not named: " + error
        return "ok"
    }

    // 3. Usage text is not a map.
    function usageTextIsNotAMap() {
        let adapter = make()
        adapter.openOverlay()
        reply(adapter, "usage: iarch-cheatsheet [-h] [--query Q]", 2)
        let map = adapter.map
        adapter.destroy()
        if (map !== null) return "usage text was kept as a map"
        return "ok"
    }

    // 4. The overlay opens before the map arrives, so the key is never dead.
    function theOverlayOpensBeforeTheMap() {
        let adapter = make()
        let started = adapter.openOverlay()
        let open = adapter.open
        let reading = adapter.reading
        adapter.destroy()
        if (!open) return "the overlay did not open"
        if (!reading) return "nothing was asked for"
        if (!started) return "opening did not start the read"
        return "ok"
    }

    // 5. A second open does not ask again while the first is in flight.
    function oneReadAtATime() {
        let adapter = make()
        adapter.openOverlay()
        let second = adapter.ask()
        adapter.destroy()
        if (second) return "a second read was accepted while one was in flight"
        return "ok"
    }

    // 6. Toggling is one verb, and closing clears nothing it will need again.
    function toggleOpensAndCloses() {
        let adapter = make()
        adapter.openOverlay()
        reply(adapter, answer(), 0)
        let opened = adapter.open
        adapter.ipc.toggle()
        let closed = adapter.open
        let kept = adapter.map !== null
        adapter.ipc.toggle()
        let reopened = adapter.open
        adapter.destroy()
        if (!opened) return "it was not open after opening"
        if (closed) return "toggle did not close it"
        if (!kept) return "closing threw the map away"
        if (!reopened) return "toggle did not reopen it"
        return "ok"
    }

    // 7. A timeout is a stated absence, not a hang.
    function aTimeoutIsStated() {
        let adapter = make()
        adapter.openOverlay()
        adapter.timeout.triggered()
        let error = adapter.error
        let reading = adapter.reading
        adapter.destroy()
        if (reading) return "a timed-out read is still reading"
        if (error.indexOf("in time") < 0) return "the timeout was not explained: " + error
        return "ok"
    }
}
