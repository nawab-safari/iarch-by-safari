// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Offscreen harness for the OSD: every kind builds, the gauge appears only where a
// fraction means something, and two popups in the same second do not fight.
import QtQuick
import "../../iarch/shell/surfaces/osd" as Osd
import "../../iarch/shell/surfaces/osd/osd_state.js" as State

Item {
    id: root
    width: 600
    height: 300
    property var state: null
    property real now: 0
    property var osdAdapter: ({ state: null, now: 0 })

    Component { id: osdComponent; Osd.PureOsd { } }

    function build(withState) {
        let view = osdComponent.createObject(root, { width: 280, height: 64, osd: withState || root.osdAdapter })
        if (view === null) return null
        return view
    }

    // 1. Every kind in the closed set can be drawn.
    function everyKindBuilds() {
        let view = build()
        if (view === null) return "the OSD did not build"
        for (let kind of State.KINDS) {
            let s = State.show(null, kind, 0.5, 1000, "")
            if (s === null) return kind + " produced no state"
            view.osd = { state: s, now: 1100 }
            if (view.text === "") return kind + " drew no text"
        }
        return "ok"
    }

    // 2. A gauge appears for volumes and brightness, and never for a message.
    function gaugeOnlyWhereMeaningful() {
        let view = build()
        let cases = [["volume", true], ["microphone", true], ["brightness", true],
                     ["caps-lock", false], ["layout", false], ["colour", false], ["screenshot", false]]
        for (let pair of cases) {
            view.osd = { state: State.show(null, pair[0], 0.4, 1000, ""), now: 1100 }
            if (view.hasGauge !== pair[1])
                return pair[0] + " hasGauge was " + view.hasGauge
        }
        return "ok"
    }

    // 3. Volume reads as a percentage a person can check against wpctl.
    function volumeReadsAsPercent() {
        let view = build()
        view.osd = { state: State.show(null, "volume", 0.55, 1000, ""), now: 1100 }
        if (view.text !== "Volume 55%") return "volume text is " + view.text
        view.osd = { state: State.show(null, "brightness", 1.0, 1000, ""), now: 1100 }
        if (view.text !== "Brightness 100%") return "brightness text is " + view.text
        return "ok"
    }

    // 4. Caps lock says on or off rather than showing a fraction nobody asked for.
    function capsLockIsAWord() {
        let on = State.show(null, "caps-lock", 1, 1000, "")
        if (State.describe(on) !== "Caps Lock on") return "caps on reads " + State.describe(on)
        let off = State.show(null, "caps-lock", 0, 1000, "")
        if (State.describe(off) !== "Caps Lock off") return "caps off reads " + State.describe(off)
        return "ok"
    }

    // 5. The OSD hides itself after its own duration, and not before.
    function hidesAfterItsDuration() {
        let s = State.show(null, "volume", 0.5, 1000, "")
        if (!State.visible(s, 2000)) return "a volume change hid after a second"
        if (State.visible(s, 1000 + State.duration("volume"))) return "it did not hide at its duration"
        let shot = State.show(null, "screenshot", 0, 1000, "Screenshot saved to shot.png")
        if (!State.visible(shot, 3500)) return "a screenshot confirmation hid too soon"
        return "ok"
    }

    // 6. Repeating a sticky message does not keep it on screen forever.
    function stickyDoesNotRestart() {
        let first = State.show(null, "caps-lock", 1, 1000, "")
        let second = State.show(first, "caps-lock", 1, 5000, "")
        if (second.shownAt !== first.shownAt) return "caps lock restarted its clock at " + second.shownAt
        if (State.visible(second, 10000)) return "a repeatedly announced caps lock never hid"
        let changed = State.show(first, "caps-lock", 0, 5000, "")
        if (changed.shownAt !== 5000) return "turning caps lock off did not restart the clock"
        return "ok"
    }

    // 7. A new kind replaces the old one rather than stacking.
    function oneAtATime() {
        let volume = State.show(null, "volume", 0.5, 1000, "")
        let layout = State.show(volume, "layout", 0, 1100, "US")
        if (layout.kind !== "layout") return "the second popup did not replace the first"
        if (State.visible(layout, 1200) !== true) return "the replacement is not visible"
        return "ok"
    }

    // 8. A device value outside 0..1 or a NaN does not become a broken gauge.
    function fractionsAreClamped() {
        if (State.fraction(1.8) !== 1) return "a value above one was not clamped"
        if (State.fraction(-0.2) !== 0) return "a negative value was not clamped"
        if (State.fraction(NaN) !== 0) return "NaN became something other than zero"
        if (State.fraction("0.5") !== 0) return "a string was accepted as a number"
        return "ok"
    }

    // 9. An unknown kind is refused rather than drawn blank.
    function unknownKindRefused() {
        if (State.show(null, "coffee", 0.5, 1000, "") !== null) return "an unknown kind produced a state"
        if (State.show(null, "volume", 0.5, 1000, "") === null) return "a known kind was refused"
        return "ok"
    }
}
