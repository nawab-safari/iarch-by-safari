// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The bar's content blocks, in order, with no opinion about geometry.
//
// Inputs: `blocks` (validated names from services/bar_layout.js), `services`, and
// `variant` (only to size a few blocks). Output: a Row of block widgets that
// emits `activated(name)` when one is clicked. The five variants each wrap this in
// their own shape, so a block renders once and looks the same in every variant.
// Pure QtQuick; services are read-only here. Rendering is UNTESTED-LIVE.
pragma ComponentBehavior: Bound
import QtQuick
import "../../components" as C
import "../../runtime" as Runtime

Row {
    id: root
    property var blocks: []
    property var services: ({})
    property string variant: "wide-bell"
    signal activated(string name)

    readonly property var compositor: services.compositor || null
    readonly property var clock: services.clock || null
    readonly property var battery: services.battery || null
    readonly property var network: services.network || null
    readonly property var bluetooth: services.bluetooth || null
    readonly property var keyboard: services.keyboard || null
    readonly property var media: services.media || null
    readonly property var notifications: services.notifications || null
    readonly property var stats: services.stats || null
    readonly property int currentWorkspace: compositor && compositor.focusedWorkspace && compositor.focusedWorkspace.id >= 1 &&
                                            compositor.focusedWorkspace.id <= 10 ? compositor.focusedWorkspace.id : 1

    // Each reader normalises one service to the text a block shows, so a block that
    // is missing its service still renders a dash rather than the word "undefined".
    function blockText(name) {
        if (name === "wifi") return network && network.available ? "Wi-Fi " + String(network.ssid || "off").slice(0, 32) : "Wi-Fi –"
        if (name === "bluetooth") return bluetooth && bluetooth.available && bluetooth.powered ? "Bluetooth on" : "Bluetooth –"
        if (name === "keyboard") return keyboard && keyboard.available ? String(keyboard.layout || "–").slice(0, 40) : "Keyboard –"
        if (name === "battery") return battery && battery.available ? "Battery " + Math.round(battery.percentage * 100) + "%" : "Battery –"
        if (name === "window-title") return compositor && compositor.activeWindow ? String(compositor.activeWindow.title || "Desktop").slice(0, 120) : "Desktop"
        if (name === "notifications") return "Notifications " + (notifications && notifications.available ? notifications.count : "–")
        if (name === "media") return media && media.available ? String(media.title || "Media").slice(0, 30) : "Media"
        return ""
    }
    function clockText() { return clock && clock.available ? String(clock.timeText || "--:--").slice(0, 20) : "--:--" }
    function dateText() {
        if (!clock || !clock.available || !clock.now) return ""
        return Qt.formatDate(clock.now, "d MMM")
    }
    function cpuFraction() { return stats && stats.available && stats.cpuPercent >= 0 ? Math.min(1, stats.cpuPercent / 100) : 0 }
    function cpuLabel() { return stats && stats.available && stats.cpuPercent >= 0 ? Math.round(stats.cpuPercent) + "%" : "–" }
    function batteryFraction() { return battery && battery.available ? Math.min(1, Math.max(0, battery.percentage)) : 0 }
    function batteryLabel() { return battery && battery.available ? Math.round(battery.percentage * 100) + "%" : "–" }
    function networkFraction() { return network && network.available && typeof network.signal === "number" ? Math.min(1, Math.max(0, network.signal / 100)) : 0 }
    function occupiedWorkspaces() {
        if (!compositor || !compositor.available) return []
        return Array.from(compositor.workspaces)
            .map(function(w) { return w && w.id })
            .filter(function(id) { return Number.isInteger(id) && id >= 1 && id <= 10 })
    }
    function requestWorkspace(id) { if (compositor && !compositor.requestWorkspace(id)) root.activated("workspace-unavailable") }
    function requestSpecial() { if (compositor) compositor.toggleSpecialWorkspace() }
    function isInteractive(name) {
        return name === "settings" || name === "search" || name === "media" || name === "capture" ||
               name === "notifications" || name === "window-title"
    }

    spacing: Runtime.Theme.spacingMedium

    Repeater {
        model: root.blocks
        Loader {
            id: block
            required property string modelData
            // A Component nested in this file cannot see the Loader's own id, so the
            // name is handed over as a plain property. Reading `block.modelData`
            // from inside a Component is a ReferenceError, not a warning: the
            // delegation simply fails and the bar renders an empty block.
            property string blockName: modelData
            anchors.verticalCenter: parent.verticalCenter
            sourceComponent: modelData === "workspaces" ? workspaces :
                             modelData === "gauges" ? gauges :
                             modelData === "clock" ? clockBlock :
                             modelData === "search" ? searchButton :
                             modelData === "settings" ? settingsButton :
                             modelData === "media" ? mediaChip :
                             modelData === "notifications" ? bell : label
        }
    }

    Component {
        id: label
        Text {
            id: labelText
            // Declared here as well as on the Loader: a Component is a separate
            // scope, and the property that carries the name has to exist in it.
            property string blockName: ""
            text: root.blockText(labelText.blockName)
            textFormat: Text.PlainText
            color: Runtime.Theme.text
            font.family: Runtime.Theme.fontUi
            elide: Text.ElideRight
            maximumLineCount: 1
            width: labelText.blockName === "window-title" ? 160 : implicitWidth
            verticalAlignment: Text.AlignVCenter
            MouseArea { anchors.fill: parent; onClicked: root.activated(labelText.blockName) }
        }
    }
    Component {
        id: workspaces
        C.WorkspaceIndicator {
            style: root.variant === "pills" ? "pill-group" : root.variant === "center" ? "bubbles" : "dots"
            current: root.currentWorkspace
            occupied: root.occupiedWorkspaces()
            enabled: !!root.compositor && root.compositor.available
            onWorkspaceRequested: function(id) { root.requestWorkspace(id) }
            onSpecialRequested: root.requestSpecial()
        }
    }
    Component {
        id: gauges
        Row {
            spacing: Runtime.Theme.spacingSmall
            C.RingGauge { width: 28; height: 28; value: root.cpuFraction(); label: root.cpuLabel() }
            C.RingGauge { width: 28; height: 28; value: root.networkFraction(); label: "Net" }
            C.RingGauge { width: 28; height: 28; value: root.batteryFraction(); label: root.batteryLabel() }
        }
    }
    Component {
        id: clockBlock
        Column {
            spacing: 0
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.clockText(); textFormat: Text.PlainText
                color: Runtime.Theme.text; font.family: Runtime.Theme.fontUi; font.bold: true
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: root.dateText().length > 0
                text: root.dateText(); textFormat: Text.PlainText
                color: Runtime.Theme.secondary; font.family: Runtime.Theme.fontUi; font.pixelSize: 10
            }
        }
    }
    Component {
        id: searchButton
        C.RoundIconButton {
            iconText: "⌕"
            Accessible.name: "Search"
            onClicked: root.activated("search")
        }
    }
    Component {
        id: settingsButton
        C.IconButton {
            iconText: "⚙"
            Accessible.name: "System settings"
            onClicked: root.activated("settings")
        }
    }
    Component {
        id: mediaChip
        C.PillButton {
            text: root.media && root.media.available
                  ? String(root.media.title || "Media").slice(0, 30) + (root.media.playing ? "  ❚❚" : "  ▶")
                  : "Media"
            enabled: !!root.media && root.media.canToggle === true
            onClicked: root.activated("media")
        }
    }
    Component {
        id: bell
        C.PillButton {
            text: "Notifications " + (root.notifications && root.notifications.available ? root.notifications.count : "–")
            onClicked: root.activated("notifications")
        }
    }
}
