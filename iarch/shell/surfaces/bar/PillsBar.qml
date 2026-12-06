// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Bar variant "pills": three separate floating rounded pills — media, workspaces,
// and clock with status — with gaps between them, not one continuous bar.
//
// Inputs: `blocks`, `services`, `gap`. Output: three pills laid out left to right.
// Part 3 also names a right-hand status pile; a bar only has one row, so the
// status pill is anchored to the right edge and the other two sit at the left.
// Pure QtQuick; the window is the adapter's. Rendering is UNTESTED-LIVE.
pragma ComponentBehavior: Bound
import QtQuick
import "../../runtime" as Runtime
import "geometry.js" as Layout
import "." as Bar

Item {
    id: root
    property var blocks: []
    property var services: ({})
    property int gap: 12
    signal activated(string name)

    readonly property var pills: Layout.groups("pills", blocks)
    // Name the three groups by what they carry, so a pack that omits "media" gets
    // two pills rather than an empty one.
    function name(index) {
        let group = root.pills[index] || []
        return group.indexOf("workspaces") >= 0 ? "workspaces" : group.indexOf("media") >= 0 ? "media" : "status"
    }

    Row {
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        spacing: root.gap
        Repeater {
            model: Math.max(0, root.pills.length - (root.pills.length > 1 ? 1 : 0))
            Rectangle {
                id: pill
                required property int index
                readonly property string label: root.name(index)
                width: content.implicitWidth + Runtime.Theme.spacingLarge * 2
                height: root.height
                radius: height / 2
                color: Runtime.Theme.surface
                border.width: Runtime.Theme.borderWidth
                border.color: Runtime.Theme.outline
                Bar.BarBlocks {
                    id: content
                    anchors.centerIn: parent
                    variant: "pills"
                    blocks: root.pills[pill.index] || []
                    services: root.services
                    onActivated: function(name) { root.activated(name) }
                }
            }
        }
    }
    Rectangle {
        id: status
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: statusContent.implicitWidth + Runtime.Theme.spacingLarge * 2
        height: root.height
        radius: height / 2
        color: Runtime.Theme.surface
        border.width: Runtime.Theme.borderWidth
        border.color: Runtime.Theme.outline
        Bar.BarBlocks {
            id: statusContent
            anchors.centerIn: parent
            variant: "pills"
            blocks: root.pills.length > 1 ? (root.pills[root.pills.length - 1] || []) : []
            services: root.services
            onActivated: function(name) { root.activated(name) }
        }
    }
}
