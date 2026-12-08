// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Offscreen harness for the notification centre: the surface builds against a fake
// adapter, asks for the right withdrawals, and cannot withdraw anything itself.
//
// The fake adapter is the point. The real one needs a running notification server, and
// everything the surface decides -- which cards are shown, which have expired, what a
// dismiss does to the card below it -- is answered from the records it is handed.
import QtQuick
import "../../iarch/shell/surfaces/notifications" as N
import "../../iarch/shell/surfaces/notifications/notification_centre.js" as Centre

Item {
    id: root
    width: 420
    height: 600

    property var dismissed: []
    property var acted: []
    property var hovered: []

    Component { id: centreComponent; N.PureNotificationCentre { } }

    function build(records, now, mode) {
        let view = centreComponent.createObject(root, {
            width: 400,
            mode: mode || "toasts",
            centre: { records: records || [], now: now || 0, hoveredId: null, paused: false }
        })
        if (view === null) { dismissed = dismissed.concat(["build failed"]); return null }
        view.dismissRequested.connect(function(id) { root.dismissed = root.dismissed.concat([id]) })
        view.actionRequested.connect(function(id, ident) { root.acted = root.acted.concat([id + ":" + ident]) })
        view.hovered.connect(function(id) { root.hovered = root.hovered.concat([id]) })
        return view
    }

    // 1. An empty centre draws the empty state and claims nothing.
    function buildsEmpty() {
        let view = build([], 1000, "toasts")
        if (view === null) return "the centre did not build"
        if (!view.empty) return "an empty centre did not report itself empty"
        if (view.unread !== 0) return "an empty centre claimed " + view.unread + " unread"
        view.destroy()
        return "ok"
    }

    // 2. Cards are newest first, and only the newest maximumVisible are drawn.
    function newestFirstAndBounded() {
        let records = []
        for (let i = 0; i < 9; i++) records.push({ id: i, appName: "app" + i, summary: "s" + i, timestamp: 1000 + i })
        let view = build(records, 2000, "toasts")
        if (view === null) return "the centre did not build"
        if (view.shown.length !== 5) return "drew " + view.shown.length + " of 9, expected 5"
        if (Number(view.shown[0].id) !== 8) return "the first card was id " + view.shown[0].id + ", expected the newest (8)"
        if (Number(view.shown[4].id) !== 4) return "the last card was id " + view.shown[4].id + ", expected 4"
        view.destroy()
        return "ok"
    }

    // 3. The surface names what has expired and withdraws nothing itself.
    function expiredIsAskedNotDone() {
        let records = [
            { id: "old", appName: "a", summary: "old", timestamp: 1000 },
            { id: "new", appName: "a", summary: "new", timestamp: 1900 }
        ]
        // 7000, not 5000: the lifetime is the shell's 6000 ms, so a card born at 1000
        // is expired at 7000 and not one millisecond before. The first version of this
        // harness used 5000 and read the correct empty answer as a bug.
        let view = build(records, 7000, "toasts")
        if (view === null) return "the centre did not build"
        let ids = view.expiredIds()
        if (ids.length !== 1 || ids[0] !== "old") return "asked to withdraw " + JSON.stringify(ids)
        if (root.dismissed.length !== 0) return "the surface withdrew something by itself"
        view.destroy()
        return "ok"
    }

    // 4. A hovered card is not named, however long it has been up.
    function hoverPausesOneCard() {
        let records = [{ id: "held", appName: "a", summary: "held", timestamp: 1000 }]
        let view = centreComponent.createObject(root, {
            width: 400, mode: "toasts",
            centre: { records: records, now: 99999, hoveredId: "held", paused: true }
        })
        if (view === null) return "the centre did not build"
        // The surface must ask about the same id the adapter says is hovered, or the
        // pause it reports and the pause it honours are two different cards.
        let ids = view.expiredIds()
        view.destroy()
        if (ids.length !== 0) return "a hovered card was named for withdrawal: " + JSON.stringify(ids)
        return "ok"
    }

    // 5. An urgent card is never named, because its lifetime is zero.
    function urgentOutlivesTheClock() {
        let records = [{ id: "crit", appName: "a", summary: "s", urgency: 2, timestamp: 1000 }]
        let view = build(records, 999999, "toasts")
        if (view === null) return "the centre did not build"
        let ids = view.expiredIds()
        view.destroy()
        if (ids.length !== 0) return "an urgent card was withdrawn: " + JSON.stringify(ids)
        return "ok"
    }

    // 6. Dismissing a card reports its id, once, and none of the others.
    function dismissReportsOneId() {
        let records = [
            { id: "a", appName: "x", summary: "a", timestamp: 1000 },
            { id: "b", appName: "x", summary: "b", timestamp: 1100 }
        ]
        let view = build(records, 1200, "toasts")
        if (view === null) return "the centre did not build"
        view.dismissRequested("b")
        view.destroy()
        if (root.dismissed.length !== 1 || root.dismissed[0] !== "b") {
            return "dismiss reported " + JSON.stringify(root.dismissed)
        }
        return "ok"
    }

    // 7. History mode shows what has gone, and grouping puts the newest app first.
    function historyAndGrouping() {
        let records = [
            { id: 1, appName: "Older", summary: "first", timestamp: 1000 },
            { id: 2, appName: "Newer", summary: "second", timestamp: 2000 },
            { id: 3, appName: "Newer", summary: "third", timestamp: 2100 }
        ]
        let view = build(records, 2200, "history")
        if (view === null) return "the centre did not build"
        if (view.past.length !== 3) return "history held " + view.past.length + " of 3"
        view.destroy()
        let grouped = build(records, 2200, "grouped")
        if (grouped === null) return "the grouped centre did not build"
        if (grouped.grouped.length !== 2) return "grouped into " + grouped.grouped.length + ", expected 2"
        if (grouped.grouped[0].app !== "Newer") return "first group was " + grouped.grouped[0].app
        if (grouped.grouped[0].records.length !== 2) return "the newer group held " + grouped.grouped[0].records.length
        grouped.destroy()
        return "ok"
    }

    // 8. A record with no usable fields is drawn as a card, not as "undefined".
    function nullRecordsDoNotRenderAsUndefined() {
        let records = [null, { id: 7 }, { id: 8, summary: null, body: null }]
        let view = build(records, 5000, "toasts")
        if (view === null) return "the centre did not build"
        if (view.shown.length !== 2) return "drew " + view.shown.length + ", expected the 2 real records"
        let label = Centre.appLabel({})
        if (label !== "Notification") return "an unnamed notification was labelled " + label
        view.destroy()
        return "ok"
    }
}
