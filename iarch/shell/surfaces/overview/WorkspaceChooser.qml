// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The workspace list that appears for "Dump windows to workspace" and "Swap
// windows with workspace". Ten rows, never a free-text target: a workspace number
// the compositor does not have cannot be asked for.
//
// Inputs: `visible`, `title`, `excluded` (the workspace the action started from).
// Output: `chosen(workspace)` or `cancelled()`. Pure QtQuick. Rendering is
// UNTESTED-LIVE.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import "../../runtime" as Runtime

Popup {
    id: root
    property string title: "Workspace"
    property int excluded: 0
    signal chosen(int workspace)
    signal cancelled()

    modal: true
    focus: true
    padding: Runtime.Theme.spacingMedium
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    onClosed: root.cancelled()

    background: Rectangle {
        color: Runtime.Theme.background
        radius: Runtime.Theme.radiusMedium
        border.width: Runtime.Theme.borderWidth
        border.color: Runtime.Theme.outline
    }
    contentItem: Column {
        spacing: Runtime.Theme.spacingSmall
        Text {
            text: root.title
            textFormat: Text.PlainText
            color: Runtime.Theme.secondary
            font.family: Runtime.Theme.fontUi
        }
        Repeater {
            model: 10
            Rectangle {
                id: row
                required property int index
                readonly property int workspaceId: index + 1
                width: 180
                height: 28
                radius: Runtime.Theme.radiusSmall
                color: mouse.containsMouse ? Runtime.Theme.surface : "transparent"
                opacity: root.excluded === workspaceId ? 0.4 : 1
                Text {
                    anchors.fill: parent
                    anchors.leftMargin: Runtime.Theme.spacingSmall
                    text: "Workspace " + row.workspaceId
                    textFormat: Text.PlainText
                    color: Runtime.Theme.text
                    font.family: Runtime.Theme.fontUi
                    verticalAlignment: Text.AlignVCenter
                }
                MouseArea {
                    id: mouse
                    anchors.fill: parent
                    hoverEnabled: true
                    enabled: root.excluded !== row.workspaceId
                    onClicked: { root.chosen(row.workspaceId); root.close() }
                }
            }
        }
    }
}
