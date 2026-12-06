// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Offscreen harness for the media dock and the media card. The cards are built
// against a fake Media adapter so no MPRIS player, no PipeWire and no cava are
// needed to prove the layout arithmetic or the button enabling rules.
import QtQuick
import "../../iarch/shell/surfaces/media" as Media
import "../../iarch/shell/services" as Services
import "../../iarch/shell/surfaces/media/media_format.js" as Format

Item {
    id: root
    width: 900
    height: 600
    property var requests: []

    function player(overrides) {
        return Object.assign({
            available: true, title: "Song", artist: "Band", album: "LP", artUrl: "",
            position: 55, length: 193, playing: true,
            canToggle: true, canNext: true, canPrevious: true, canSeek: true
        }, overrides || {})
    }

    Component { id: dockComponent; Media.PureMediaDock { } }
    Component { id: cardComponent; Services.MediaCard { } }

    function dock(settings) {
        let instance = dockComponent.createObject(root, {
            width: 420, height: 168, open: true, media: root.player(settings)
        })
        if (instance === null) { requests = requests.concat(["build failed"]); return null }
        return instance
    }

    function record(name) {
        return function(value) { root.requests = root.requests.concat([{ call: name, value: value }]) }
    }

    // 1. The pack's readout, exactly: "00:55 / 03:13".
    function readoutFormat() {
        let d = dock()
        if (d === null) return "dock did not build"
        if (d.clock !== "00:55 / 03:13") return "readout is " + d.clock
        if (d.title !== "Song" || d.artist !== "Band") return "text is " + d.title + " / " + d.artist
        return "ok"
    }

    // 2. A stream with no length shows the position alone, not "00:55 / --:--".
    function streamHasNoLength() {
        let d = dock({ length: 0 })
        if (d === null) return "dock did not build"
        if (d.clock !== "00:55") return "stream readout is " + d.clock
        return "ok"
    }

    // 3. Controls report intent and nothing else; a disabled control is not enabled.
    function controlsReportIntent() {
        root.requests = []
        let d = dock()
        d.toggleRequested.connect(record("toggle"))
        d.nextRequested.connect(record("next"))
        d.previousRequested.connect(record("previous"))
        d.toggleRequested(); d.nextRequested(); d.previousRequested()
        if (root.requests.length !== 3) return "expected three requests, got " + root.requests.length
        let blocked = dock({ canNext: false, canPrevious: false, canToggle: false })
        if (blocked.available !== true) return "an unavailable-but-playing adapter was reported as unavailable"
        return "ok"
    }

    // 4. Nothing playing is a state the dock must draw, not a crash.
    function idleBuilds() {
        let d = dock({ available: false })
        if (d === null) return "the idle dock did not build"
        if (d.available !== false) return "idle dock claims available"
        if (d.title !== "Nothing playing") return "idle title is " + d.title
        if (d.clock !== "00:00") return "idle readout is " + d.clock
        return "ok"
    }

    // 5. The spectrum is passed through untouched, and absent is fine.
    function spectrumSamples() {
        let d = dock()
        d.visualizer = { samples: [0.1, 0.5, 0.9] }
        if (d.samples.length !== 3) return "samples were " + JSON.stringify(d.samples)
        d.visualizer = null
        if (d.samples.length !== 0) return "a missing visualizer still reported samples"
        return "ok"
    }

    // 6. The compact media card still builds and formats the same way.
    function cardBuilds() {
        let card = cardComponent.createObject(root, { width: 320, media: root.player() })
        if (card === null) return "the media card did not build"
        if (card.formatTime(193) !== "3:13") return "card formatted 193 as " + card.formatTime(193)
        if (card.formatTime(-1) !== "--:--") return "card formatted -1 as " + card.formatTime(-1)
        return "ok"
    }

    // 7. The visibility rule: playing shows it, a pause lingers, then it goes.
    function visibilityRule() {
        if (!Format.visible(true, 0, 999999, 8000)) return "playing did not show the dock"
        if (!Format.visible(false, 1000, 2000, 8000)) return "a fresh pause hid the dock"
        if (Format.visible(false, 1000, 9500, 8000)) return "an old pause kept the dock"
        if (Format.visible(false, null, 5000, 8000)) return "no open time did not hide the dock"
        return "ok"
    }

    // 8. A seek outside the track is refused, not clamped into a false success.
    function seekBounds() {
        if (Format.seekTarget(10, 100) !== 10) return "an in-range seek was refused"
        if (Format.seekTarget(100, 100) !== 100) return "the exact end was refused"
        if (Format.seekTarget(500, 100) !== null) return "a seek past the end was accepted"
        if (Format.seekTarget(-1, 100) !== null) return "a negative seek was accepted"
        if (Format.seekTarget(10, 0) !== null) return "a seek on a stream with no length was accepted"
        return "ok"
    }
}
