// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Offscreen harness for the diagnostics overlay: it draws what the tools answered, and a
// check that did not run is never drawn as a check that passed.
import QtQuick
import "../../iarch/shell/surfaces/diagnostics" as Diagnostics

Item {
    id: root
    width: 500
    height: 700

    property var dismissed: []

    Component { id: overlayComponent; Diagnostics.PureDiagnosticsOverlay { } }

    function build(subject, report, shownAt, now) {
        let view = overlayComponent.createObject(root, {
            width: 420,
            subject: subject,
            report: report,
            shownAt: shownAt === undefined ? 0 : shownAt,
            now: now === undefined ? 0 : now
        })
        if (view === null) { dismissed = dismissed.concat(["build failed"]); return null }
        view.dismissRequested.connect(function () { root.dismissed = root.dismissed.concat(["dismissed"]) })
        return view
    }

    // A real `iarch-anim current --json` answer, trimmed to the fields the overlay reads.
    function motionAnswer(overrides) {
        let base = {
            state: { preset: "smooth", speed: 1.0, reduce_motion: false },
            effective: {
                preset: "smooth", label: "Smooth", multiplier: 1.0, reduce_motion: false,
                events: [{ leaf: "windows", enabled: true }, { leaf: "fade", enabled: false }]
            },
            on_disk_matches_state: true,
            warnings: [],
            verification: { verdict: "pass", luac: true, configerrors: true }
        }
        if (overrides) for (let key in overrides) base[key] = overrides[key]
        return base
    }

    function shellAnswer() {
        return {
            engines: {
                classic: { name: "noctalia", pids: [1234], searched: true, note: null },
                dynamic: { name: "quickshell", pids: [], searched: true, note: null }
            },
            violations: [],
            record: { engine: "classic", stored: true },
            notification: { searched: true, unique_name: ":1.42", engine: "noctalia" },
            daemons: { searched: true, names: [] }
        }
    }

    // 1. A clean motion answer has no row that needs looking at, and the summary says so.
    function motionClean() {
        let view = build("motion", motionAnswer())
        if (view === null) return "the overlay did not build"
        let rows = view.rows
        let summary = view.summary
        let heading = view.heading
        view.destroy()
        if (rows.length < 4) return "drew " + rows.length + " rows"
        let bad = rows.filter(function (r) { return r.state !== "ok" })
        if (bad.length) return "a clean answer carried " + bad.map(function (r) { return r.label + "=" + r.state }).join(",")
        // A clean overlay also says nothing about a missing answer.
        if (view.answered !== true) return "a real answer was drawn as no answer"
        if (summary !== "Everything checked out") return "summary was " + summary
        if (heading !== "Motion") return "heading was " + heading
        return "ok"
    }

    // 2. A verification that did not run is `unknown`, never `ok`.
    function notCheckedIsNotAPass() {
        let view = build("motion", motionAnswer({
            verification: { verdict: "not-run", luac: null, configerrors: null }
        }))
        if (view === null) return "the overlay did not build"
        let row = view.rows.filter(function (r) { return r.id === "verification" })[0]
        let summary = view.summary
        view.destroy()
        if (!row) return "there was no verification row"
        if (row.state === "ok") return "a check that never ran was drawn as a pass"
        if (row.state !== "unknown") return "the state was " + row.state
        if (row.detail.indexOf("not") < 0 && row.detail.indexOf("no luac") < 0) return "the detail was " + row.detail
        if (summary === "Everything checked out") return "the summary claimed everything checked out"
        return "ok"
    }

    // 3. A failed check is a warning with the reason named.
    function failedCheckIsAWarning() {
        let view = build("motion", motionAnswer({
            verification: { verdict: "fail", luac: "lua: line 4: unexpected symbol", configerrors: null }
        }))
        if (view === null) return "the overlay did not build"
        let row = view.rows.filter(function (r) { return r.id === "verification" })[0]
        view.destroy()
        if (row.state !== "warn") return "a failed check was " + row.state
        if (row.detail.indexOf("line 4") < 0) return "the compiler message was dropped: " + row.detail
        return "ok"
    }

    // 4. A preset that did not reach the disk is a warning, not a pass.
    function notOnDiskIsAWarning() {
        let view = build("motion", motionAnswer({ on_disk_matches_state: false }))
        if (view === null) return "the overlay did not build"
        let row = view.rows.filter(function (r) { return r.id === "disk" })[0]
        view.destroy()
        if (row.state !== "warn") return "a drifted file was " + row.state
        return "ok"
    }

    // 5. Reduced motion is stated, because a speed of 1.0x with motion off explains
    //    itself only if the overlay says so.
    function reducedMotionIsStated() {
        let view = build("motion", motionAnswer({
            effective: { label: "Minimal", multiplier: 1.0, reduce_motion: true, events: [] }
        }))
        if (view === null) return "the overlay did not build"
        let row = view.rows.filter(function (r) { return r.id === "speed" })[0]
        view.destroy()
        if (row.state !== "warn") return "reduced motion was " + row.state
        if (row.detail.indexOf("nothing animates") < 0) return "the detail was " + row.detail
        return "ok"
    }

    // 6. A shell answer with a conflict names it.
    function shellConflictIsNamed() {
        let answer = shellAnswer()
        answer.violations = ["both engines are running"]
        answer.daemons = { searched: true, names: ["dunst"] }
        let view = build("shell", answer)
        if (view === null) return "the overlay did not build"
        let rows = view.rows
        let conflicts = rows.filter(function (r) { return r.id === "violations" })[0]
        let others = rows.filter(function (r) { return r.id === "daemons" })[0]
        view.destroy()
        if (conflicts.state !== "warn" || conflicts.detail.indexOf("both engines") < 0) {
            return "the conflict row was " + conflicts.state + ": " + conflicts.detail
        }
        if (others.state !== "warn" || others.detail.indexOf("dunst") < 0) {
            return "the daemon row was " + others.state + ": " + others.detail
        }
        return "ok"
    }

    // 7. A bus that was not asked about stays unknown, with the tool's own reason.
    function unaskedBusStaysUnknown() {
        let answer = shellAnswer()
        answer.notification = { searched: false, unique_name: null, pid: null,
                                note: "dbus-send is not installed, so the session bus was not asked" }
        let view = build("shell", answer)
        if (view === null) return "the overlay did not build"
        let row = view.rows.filter(function (r) { return r.id === "bus" })[0]
        view.destroy()
        if (row.state !== "unknown") return "an unasked bus was " + row.state
        if (row.detail.indexOf("dbus-send") < 0) return "the reason was dropped: " + row.detail
        return "ok"
    }

    // 8. No answer at all is `unknown`, not green.
    function noAnswerIsNotAPass() {
        let view = build("motion", null)
        if (view === null) return "the overlay did not build"
        let rows = view.rows
        let summary = view.summary
        let answered = view.answered
        view.destroy()
        let anyOk = rows.filter(function (r) { return r.state === "ok" })
        if (anyOk.length) return "an absent answer drew " + anyOk.length + " passing rows"
        if (answered) return "an absent answer counted as answered"
        if (summary === "Everything checked out") return "an absent answer claimed everything checked out"
        return "ok"
    }

    // 9. It withdraws itself, so it cannot become part of the desktop.
    function itExpires() {
        let view = build("motion", motionAnswer(), 1000, 2000)
        if (view === null) return "the overlay did not build"
        if (view.expiring) return "a two-second-old overlay was already expiring"
        view.now = 1000 + 13000
        let dismissed = view.dismissed
        let asked = root.dismissed.length
        view.destroy()
        if (!dismissed) return "an overlay past its lifetime did not mark itself dismissed"
        if (asked !== 1) return "it asked to be dismissed " + asked + " times, not once"
        return "ok"
    }

    // 11. A second dismissal is not a second signal.
    function dismissalIsOnce() {
        let view = build("motion", motionAnswer(), 1000, 2000)
        if (view === null) return "the overlay did not build"
        view.now = 1000 + 13000
        view.dismiss()
        view.dismiss()
        let asked = root.dismissed.length
        view.destroy()
        if (asked !== 1) return "dismissing twice asked " + asked + " times"
        return "ok"
    }

    // 10. A fresh overlay does not expire.
    function aFreshOverlayStays() {
        let view = build("motion", motionAnswer(), 1000, 2000)
        if (view === null) return "the overlay did not build"
        let expiring = view.expiring
        let dismissed = root.dismissed.length
        view.destroy()
        if (expiring) return "a one-second-old overlay expired"
        if (dismissed !== 0) return "a fresh overlay asked to be dismissed"
        return "ok"
    }
}
