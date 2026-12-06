// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The control centre: the grid of service tiles beside the notification list.
//
// Inputs: `panel` -- the adapter's `{services, notifications, order, now, hoveredId}` --
// and the pack's `tiles` order and `panelAlpha`. Outputs: `verbRequested(string)` and
// `notificationRequested(var)`. It never sends anything itself: what a verb means is in
// `control_centre.js` and who may run it is the adapter's allowlist.
//
// Pure QtQuick. UNTESTED-LIVE: no tile has been pressed on a session. Whether a toast
// clears the bar above this panel is NOT-01, and which daemon owns the notification bus
// is NOT-05, both in docs/UNVERIFIED.md.
pragma ComponentBehavior: Bound
import QtQuick
import "../../runtime" as Runtime
import "../notifications" as Notifications
import "control_centre.js" as Control

Item {
    id: root
    property var panel: null
    property var tileOrder: []
    property real panelAlpha: Control.PANEL_FLOOR
    property int columns: 2
    property bool showNotifications: true
    // The verbs the adapter will accept. Empty means this build has no IPC, so every
    // tile is drawn disabled rather than pressing into nothing.
    property var allowedVerbs: []

    signal verbRequested(string verb)
    signal notificationRequested(var id)

    readonly property var services: panel && panel.services ? panel.services : ({})
    readonly property var tiles: Control.tiles(
        tileOrder && tileOrder.length ? tileOrder : (panel && panel.order) || [],
        services)
    readonly property var dnd: Control.disturbance(services)
    readonly property real sheetAlpha: Control.panelAlpha(panelAlpha, 0.85)

    implicitWidth: 420
    implicitHeight: header.implicitHeight + grid.implicitHeight + Runtime.Theme.spacingMedium * 2

    // The panel behind everything, at the pack's alpha but never below the floor: a
    // control centre at 0 would draw its controls on the desktop underneath.
    Rectangle {
        anchors.fill: parent
        radius: Runtime.Theme.radiusLarge
        color: Qt.rgba(Runtime.Theme.surface.r, Runtime.Theme.surface.g,
                       Runtime.Theme.surface.b, root.sheetAlpha)
        border.width: Runtime.Theme.borderWidth
        border.color: Runtime.Theme.outline
    }

    Column {
        id: header
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Runtime.Theme.spacingMedium
        spacing: 2
        Text {
            width: parent.width
            text: "Control centre"
            textFormat: Text.PlainText
            color: Runtime.Theme.text
            font.family: Runtime.Theme.fontUi
            font.bold: true
            elide: Text.ElideRight
        }
        // The one sentence that must be true when it is shown: a person who cannot
        // tell why their notifications are silent will look for a bug that is a button.
        Text {
            width: parent.width
            visible: root.dnd.known && root.dnd.on
            text: "Do not disturb · " + root.dnd.reason
            textFormat: Text.PlainText
            color: Runtime.Theme.secondary
            font.family: Runtime.Theme.fontUi
            elide: Text.ElideRight
        }
    }

    Grid {
        id: grid
        anchors.top: header.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Runtime.Theme.spacingMedium
        columns: Math.max(1, root.columns)
        spacing: Runtime.Theme.spacingSmall
        Repeater {
            model: root.tiles
            delegate: Rectangle {
                id: tile
                required property var modelData
                // Half the row, less the gap: two columns of equal width, and the same
                // arithmetic for one column or three.
                width: (grid.width - grid.spacing * (grid.columns - 1)) / grid.columns
                height: tileColumn.implicitHeight + Runtime.Theme.spacingSmall * 2
                radius: Runtime.Theme.componentRadius()
                color: tile.modelData.active
                       ? Qt.rgba(Runtime.Theme.accent.r, Runtime.Theme.accent.g,
                                 Runtime.Theme.accent.b, 0.22)
                       : Qt.rgba(Runtime.Theme.surface.r, Runtime.Theme.surface.g,
                                 Runtime.Theme.surface.b, 0.5)
                border.width: 1
                border.color: tile.modelData.active ? Runtime.Theme.accent : Runtime.Theme.outline
                opacity: tile.modelData.enabled ? 1.0 : 0.55

                Column {
                    id: tileColumn
                    anchors.centerIn: parent
                    width: parent.width - Runtime.Theme.spacingSmall * 2
                    spacing: 2
                    Text {
                        width: parent.width
                        text: tile.modelData.label
                        textFormat: Text.PlainText
                        color: Runtime.Theme.text
                        font.family: Runtime.Theme.fontUi
                        elide: Text.ElideRight
                    }
                    Text {
                        width: parent.width
                        // "Unknown" and "Off" are different words on purpose: a
                        // service that cannot report its state is not a service that
                        // is off, and drawing them the same is the lie this line
                        // exists to prevent.
                        text: tile.modelData.detail
                        textFormat: Text.PlainText
                        color: Runtime.Theme.secondary
                        font.family: Runtime.Theme.fontUi
                        elide: Text.ElideRight
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    enabled: tile.modelData.enabled && root.canRun(tile.modelData.verb)
                    onClicked: root.verbRequested(tile.modelData.verb)
                }
            }
        }
    }

    // The list under the tiles, in the notification surface's own history mode so the
    // two cannot disagree about what was missed.
    Loader {
        id: listLoader
        anchors.top: grid.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Runtime.Theme.spacingMedium
        visible: root.showNotifications
        // No height binding: a Loader sizes itself to its item's implicit size, and
        // `item` is typed QObject, so reading implicitHeight off it is both redundant
        // and a warning qmllint reports. The first version bound the height by hand and
        // was wrong twice -- once for each property the compiler could not see.
        sourceComponent: notificationsComponent
    }

    Component {
        id: notificationsComponent
        Notifications.PureNotificationCentre {
            mode: "grouped"
            centre: root.panel ? root.panel.notifications || null : null
            onDismissRequested: function (id) { root.notificationRequested(id) }
        }
    }

    // A verb the adapter will not accept is not pressable. The list comes from the
    // adapter, so this surface cannot widen it by naming a verb nobody publishes.
    function canRun(verb) {
        if (!Array.isArray(allowedVerbs) || allowedVerbs.length === 0) return false
        return allowedVerbs.indexOf(verb) >= 0
    }
}
