// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The notification centre: the stack of toast cards and the list of what was missed.
//
// Inputs: `centre` -- the adapter's `{records, now, hoveredId, paused}` -- and the
// pack's `motionStyle`. Outputs: nothing. This surface draws and asks; it never
// withdraws a notification, never starts a timer and never touches the bus. Those are
// the adapter's, and what each of them should do is in `notification_centre.js`.
//
// Pure QtQuick: no Quickshell import, so the engine can build it offscreen.
// UNTESTED-LIVE: no card has been drawn on a session, so hover-pause and the reveal
// motion are recorded in docs/UNVERIFIED.md as NOT-02 and NOT-03 rather than claimed.
pragma ComponentBehavior: Bound
import QtQuick
import "../../components" as C
import "../../runtime" as Runtime
import "notification_centre.js" as Centre

Item {
    id: root
    property var centre: null
    // "toasts", "history" or "grouped". The control centre asks for the last two.
    property string mode: "toasts"
    property string motionStyle: "slide"
    property int maximumVisible: Centre.MAX_VISIBLE
    // The shell's fallback for a notification that states none. Passed through to the
    // rule rather than left to the rule's own constant, so a pack that asks for longer
    // toasts changes one property instead of editing a .js file.
    property int defaultTimeout: Centre.DEFAULT_TIMEOUT_MS
    property int maximumHistory: 40

    signal dismissRequested(var id)
    signal actionRequested(var id, string identifier)
    signal hovered(var id)

    readonly property var records: centre && Array.isArray(centre.records) ? centre.records : []
    readonly property real now: centre && typeof centre.now === "number" ? centre.now : 0
    readonly property var hoveredId: centre ? centre.hoveredId : null
    readonly property bool paused: !!(centre && centre.paused)

    // The counts are computed once and shared: a bar badge and this surface reading
    // two different totals is the bug that makes them disagree.
    readonly property int unread: Centre.unreadCount(records)
    readonly property var shown: mode === "toasts" ? Centre.visible(records, maximumVisible) : []
    readonly property var grouped: mode === "grouped" ? Centre.groups(records) : []
    readonly property var past: mode === "history" ? Centre.history(records, maximumHistory) : []
    readonly property bool empty: shown.length === 0 && grouped.length === 0 && past.length === 0

    // The adapter asks this rather than owning its own clock, so the rule for when a
    // card goes stays in the tested file.
    function expiredIds() {
        return Centre.expired(records, now, hoveredId, defaultTimeout)
    }

    visible: !empty || mode === "history"
    implicitWidth: Runtime.Theme.spacingSmall * 2 + (mode === "toasts" ? 360 : 420)

    // The empty state, which says what will appear here rather than showing a zero.
    // A count of 0 is not information; "nothing has arrived" is.
    Text {
        visible: root.empty
        width: root.width
        text: root.mode === "history" ? "Nothing yet. Notifications you dismiss stay here."
                                      : "No notifications."
        textFormat: Text.PlainText
        color: Runtime.Theme.secondary
        font.family: Runtime.Theme.fontUi
        wrapMode: Text.Wrap
        horizontalAlignment: Text.AlignHCenter
    }

    // ---------------------------------------------------------------- the toasts
    Column {
        id: toastColumn
        visible: root.mode === "toasts"
        width: root.width
        spacing: Runtime.Theme.spacingSmall
        // Newest nearest the bar: the list is newest-first and the bar is above it, so
        // the card a person is most likely to want is the one they reach first.
        Repeater {
            model: root.shown
            delegate: Item {
                id: slot
                required property var modelData
                required property int index
                width: toastColumn.width
                // The height comes from the card, but a withdrawing card must keep its
                // slot until the animation ends or the cards below jump on the frame
                // the removal starts -- the flicker this whole file exists to avoid.
                height: card.implicitHeight
                C.NotificationCard {
                    id: card
                    width: parent.width
                    title: String(slot.modelData.summary || "")
                    body: Centre.bodyText(slot.modelData, 600)
                    urgent: Centre.urgency(slot.modelData) >= 2
                    imageSource: String(slot.modelData.image || "")
                    actions: slot.modelData.actions ? Array.from(slot.modelData.actions) : []
                    onDismissed: root.dismissRequested(slot.modelData.id)
                    onActionRequested: function (identifier) {
                        root.actionRequested(slot.modelData.id, identifier)
                    }
                    // Hover is reported, never acted on: the adapter decides whether a
                    // pointer resting on a card pauses every clock or only that card's.
                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        acceptedButtons: Qt.NoButton
                        onEntered: root.hovered(slot.modelData.id)
                        onExited: root.hovered(null)
                    }
                }
                // One fade and one slide, both from the pack's motion style. The
                // duration is the theme's, so reduce-motion collapses it to zero rather
                // than this file inventing a number.
                opacity: 1
                Behavior on opacity {
                    enabled: Runtime.Theme.animationsEnabled && root.motionStyle !== "none"
                    NumberAnimation { duration: Runtime.Theme.durationNormal; easing.type: Runtime.Theme.easing }
                }
                transform: Translate {
                    id: slideIn
                    y: 0
                }
                Component.onCompleted: {
                    if (root.motionStyle === "fade") {
                        card.opacity = 0
                        reveal.start()
                    }
                }
                Timer {
                    id: reveal
                    interval: 0
                    onTriggered: card.opacity = 1
                }
            }
        }
    }

    // --------------------------------------------------------------- the history
    Column {
        visible: root.mode === "history"
        width: root.width
        spacing: Runtime.Theme.spacingSmall
        Repeater {
            model: root.past
            delegate: Item {
                id: historySlot
                required property var modelData
                width: toastColumn.width
                height: historyBody.implicitHeight + Runtime.Theme.spacingSmall * 2
                Column {
                    id: historyBody
                    width: parent.width
                    spacing: 2
                    Text {
                        width: parent.width
                        // By the delegate's id, not by parent.parent: `parent` is this
                        // Column and its parent is the wrapper Item, which is a plain
                        // QQuickItem and carries no modelData. The id is the only
                        // spelling that says which object is meant.
                        text: Centre.appLabel(historySlot.modelData)
                        textFormat: Text.PlainText
                        color: Runtime.Theme.secondary
                        font.family: Runtime.Theme.fontUi
                        elide: Text.ElideRight
                    }
                    Text {
                        width: parent.width
                        text: String(historySlot.modelData.summary || "")
                        textFormat: Text.PlainText
                        color: Runtime.Theme.text
                        font.family: Runtime.Theme.fontUi
                        elide: Text.ElideRight
                        maximumLineCount: 2
                        wrapMode: Text.Wrap
                    }
                }
            }
        }
    }

    // --------------------------------------------------------------- the grouped
    Column {
        visible: root.mode === "grouped"
        width: root.width
        spacing: Runtime.Theme.spacingMedium
        Repeater {
            model: root.grouped
            delegate: Column {
                id: groupBlock
                required property var modelData
                width: toastColumn.width
                spacing: Runtime.Theme.spacingSmall
                Text {
                    width: parent.width
                    text: String(groupBlock.modelData.app) + (groupBlock.modelData.records.length > 1
                          ? " · " + groupBlock.modelData.records.length : "")
                    textFormat: Text.PlainText
                    color: Runtime.Theme.secondary
                    font.family: Runtime.Theme.fontUi
                    elide: Text.ElideRight
                }
                Repeater {
                    model: groupBlock.modelData.records
                    delegate: Item {
                        required property var modelData
                        width: groupBlock.width
                        height: groupCard.implicitHeight
                        C.NotificationCard {
                            id: groupCard
                            width: parent.width
                            title: String(parent.modelData.summary || "")
                            body: Centre.bodyText(parent.modelData, 400)
                            urgent: Centre.urgency(parent.modelData) >= 2
                            onDismissed: root.dismissRequested(parent.modelData.id)
                            onActionRequested: function (identifier) {
                                root.actionRequested(parent.modelData.id, identifier)
                            }
                        }
                    }
                }
            }
        }
    }
}
