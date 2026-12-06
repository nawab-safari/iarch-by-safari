// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Bar variant "center": a compact bar centred at the top holding media,
// workspaces and clock with the battery bar, plus a separate corner cluster for
// the Wi-Fi and Bluetooth icons.
//
// Inputs: `blocks`, `services`. Output: the compact bar and, when the pack asks for
// them, the corner icons. The cluster is drawn inside this item at the right edge;
// the adapter decides whether to give it its own window.
// Pure QtQuick. Rendering is UNTESTED-LIVE.
pragma ComponentBehavior: Bound
import QtQuick
import "../../components" as C
import "../../runtime" as Runtime
import "geometry.js" as Layout
import "." as Bar

Item {
    id: root
    property var blocks: []
    property var services: ({})
    signal activated(string name)

    readonly property var groups: Layout.groups("center", blocks)
    readonly property var mainBlocks: groups.length > 0 ? groups[0] : []
    readonly property var cornerBlocks: groups.length > 1 ? groups[1] : []
    readonly property var battery: services.battery || null
    readonly property real charge: battery && battery.available ? Math.min(1, Math.max(0, battery.percentage)) : 0

    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        width: main.implicitWidth + Runtime.Theme.spacingLarge * 2
        height: parent.height
        radius: height / 2
        color: Runtime.Theme.surface
        border.width: Runtime.Theme.borderWidth
        border.color: Runtime.Theme.outline

        Bar.BarBlocks {
            id: main
            anchors.centerIn: parent
            variant: "center"
            blocks: root.mainBlocks
            services: root.services
            onActivated: function(name) { root.activated(name) }
        }
        // The battery bar is part of the centred group rather than a block: Part 3
        // puts it inside the clock group, where a gauge would be too large.
        Rectangle {
            anchors.right: parent.right
            anchors.rightMargin: Runtime.Theme.spacingLarge
            anchors.verticalCenter: parent.verticalCenter
            visible: root.cornerBlocks.indexOf("battery") < 0 && root.battery !== null && root.battery.available
            width: 40
            height: 4
            radius: 2
            color: Runtime.Theme.outline
            Rectangle {
                width: Math.round(parent.width * root.charge)
                height: parent.height
                radius: 2
                color: Runtime.Theme.accent
            }
        }
    }

    Row {
        id: corner
        visible: root.cornerBlocks.length > 0
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.topMargin: parent.height + Runtime.Theme.spacingSmall
        spacing: Runtime.Theme.spacingSmall
        Repeater {
            model: root.cornerBlocks
            C.IconButton {
                required property string modelData
                iconText: modelData === "wifi" ? "🛜" : "🅱"
                Accessible.name: modelData === "wifi" ? "Wi-Fi" : "Bluetooth"
                onClicked: root.activated(modelData)
            }
        }
    }
}
