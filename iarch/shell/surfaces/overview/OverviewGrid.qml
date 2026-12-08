// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The 5-by-2 workspace grid: ten tiles, windows arranged proportionally inside
// them, one accent outline on the focused workspace.
//
// Inputs: `compositor` (a read-only adapter), `variant` ("grid-bordered" or
// "grid-plain"), `selected`, and an optional `windowFilter(window)`. Output:
// `workspaceActivated(id)`, `windowActivated(window)`, `windowMenuRequested(window)`
// and `windowDropped(window, workspace)`. No side effects here; the adapter owns
// every call to the compositor, which is why a fake compositor can drive this.
// Pure QtQuick. Rendering is UNTESTED-LIVE.
pragma ComponentBehavior: Bound
import QtQuick
import "../../runtime" as Runtime
import "../../runtime/overview.js" as Layout
import "window_actions.js" as Actions

Item {
    id: root
    property var compositor: null
    property string variant: "grid-plain"
    property int selected: 1
    property var windowFilter: null
    signal workspaceActivated(int workspace)
    signal windowActivated(var window)
    signal windowMenuRequested(var window, real x, real y)
    signal windowDropped(var window, int workspace)

    readonly property int spacing: Runtime.Theme.spacingSmall
    readonly property int tileWidth: Math.max(0, (width - spacing * 4) / 5)
    readonly property int tileHeight: Math.max(0, (height - spacing) / 2)
    readonly property bool bordered: variant === "grid-bordered"
    readonly property var cells: Layout.grid(width, height, spacing) || []

    // One pass over the compositor's model, grouped by workspace, rather than ten
    // filtered passes: the overview rebuilds on every window event, and Array.from
    // over a tracked model is the expensive part.
    readonly property var grouped: {
        let result = ({})
        if (!compositor || !compositor.available) return result
        let windows = Array.from(compositor.windows)
        for (let i = 0; i < windows.length && i < 500; ++i) {
            let window = windows[i]
            if (!window) continue
            let id = window.workspace && window.workspace.id
            if (!Number.isInteger(id) || id < 1 || id > 10) continue
            if (typeof root.windowFilter === "function" && !root.windowFilter(window)) continue
            let bucket = result[id] || (result[id] = [])
            if (bucket.length < 24) bucket.push(window)
        }
        return result
    }

    function windowsIn(workspace) {
        return grouped[workspace] || []
    }

    // The workspace under a scene position, or 0 when the position is outside.
    function workspaceAt(x, y) {
        if (x < 0 || y < 0 || x >= width || y >= height) return 0
        let column = Math.min(4, Math.floor(x / (tileWidth + spacing)))
        let row = Math.min(1, Math.floor(y / (tileHeight + spacing)))
        return row * 5 + column + 1
    }

    function focusedLabel(windows) {
        if (!windows || windows.length === 0) return ""
        let top = windows[0]
        let appId = top.wayland && top.wayland.appId ? String(top.wayland.appId).slice(0, 40) : ""
        return (appId ? appId + " — " : "") + String(top.title || "").slice(0, 60)
    }

    Repeater {
        model: 10
        Rectangle {
            id: tile
            required property int index
            readonly property int workspaceId: index + 1
            readonly property var windows: root.windowsIn(workspaceId)
            x: (index % 5) * (root.tileWidth + root.spacing)
            y: Math.floor(index / 5) * (root.tileHeight + root.spacing)
            width: root.tileWidth
            height: root.tileHeight
            color: Runtime.Theme.surface
            radius: root.bordered ? Runtime.Theme.radiusMedium : Runtime.Theme.radiusSmall
            border.width: root.selected === workspaceId ? 2 : (root.bordered ? 1 : 0)
            border.color: root.selected === workspaceId ? Runtime.Theme.accent : Runtime.Theme.outline
            clip: true
            Accessible.role: Accessible.Button
            Accessible.name: "Workspace " + workspaceId
            Accessible.description: windows.length + " windows"

            MouseArea {
                anchors.fill: parent
                onClicked: { root.selected = tile.workspaceId; root.workspaceActivated(tile.workspaceId) }
            }
            Text {
                id: number
                anchors.left: parent.left
                anchors.top: parent.top
                anchors.margins: root.spacing
                text: String(tile.workspaceId)
                textFormat: Text.PlainText
                color: root.selected === tile.workspaceId ? Runtime.Theme.accent : Runtime.Theme.secondary
                font.family: Runtime.Theme.fontDisplay
                font.bold: true
            }

            // The bordered variant's title bar carries the focused window's class
            // and title, as Part 3 asks.
            Rectangle {
                id: titleBar
                visible: root.bordered && root.selected === tile.workspaceId && tile.windows.length > 0
                anchors.top: parent.top
                anchors.right: parent.right
                anchors.left: number.right
                anchors.leftMargin: root.spacing
                height: Math.min(20, tile.height / 6)
                color: Runtime.Theme.background
                Text {
                    anchors.fill: parent
                    anchors.margins: 3
                    text: root.focusedLabel(tile.windows)
                    textFormat: Text.PlainText
                    color: Runtime.Theme.secondary
                    font.family: Runtime.Theme.fontUi
                    font.pixelSize: 10
                    elide: Text.ElideRight
                    verticalAlignment: Text.AlignVCenter
                }
            }

            // Windows sit inside the tile at their proportional size. The scale
            // call is overview.js's: a window twice as large looks twice as large.
            Item {
                id: windowLayer
                anchors.fill: parent
                anchors.margins: root.spacing
                anchors.topMargin: number.height + root.spacing * 2

                Repeater {
                    model: tile.windows
                    Rectangle {
                        id: windowTile
                        required property var modelData
                        readonly property var rect: Layout.windowRect(root.monitor(modelData), modelData, {
                            x: 0, y: 0, width: windowLayer.width, height: windowLayer.height })
                        x: rect ? rect.x : 0
                        y: rect ? rect.y : 0
                        width: rect ? Math.max(24, rect.width) : windowLayer.width
                        height: rect ? Math.max(16, rect.height) : 20
                        color: Runtime.Theme.background
                        radius: Runtime.Theme.radiusSmall
                        border.width: 1
                        border.color: Runtime.Theme.outline

                        Text {
                            anchors.fill: parent
                            anchors.margins: 2
                            text: String(windowTile.modelData.title || "Untitled").slice(0, 80)
                            textFormat: Text.PlainText
                            color: Runtime.Theme.text
                            font.family: Runtime.Theme.fontUi
                            font.pixelSize: 10
                            elide: Text.ElideRight
                            maximumLineCount: 1
                        }
                        MouseArea {
                            anchors.fill: parent
                            acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
                            drag.target: windowTile
                            drag.threshold: 10
                            onClicked: function(mouse) {
                                if (mouse.button === Qt.RightButton) root.windowMenuRequested(windowTile.modelData, mouse.x, mouse.y)
                                else if (mouse.button === Qt.MiddleButton && Actions.middleClickCloses(windowTile.modelData))
                                    root.windowMenuRequested(windowTile.modelData, -1, -1)
                                else if (mouse.button === Qt.LeftButton) root.windowActivated(windowTile.modelData)
                            }
                            onReleased: {
                                if (!drag.active) return
                                let point = mapToItem(root, width / 2, height / 2)
                                let drop = root.workspaceAt(point.x, point.y)
                                if (drop > 0 && drop !== tile.workspaceId) root.windowDropped(windowTile.modelData, drop)
                                windowTile.x = Qt.binding(function() { return windowTile.rect ? windowTile.rect.x : 0 })
                                windowTile.y = Qt.binding(function() { return windowTile.rect ? windowTile.rect.y : 0 })
                            }
                        }
                    }
                }
            }
        }
    }

    // The monitor a window is on, from the compositor's model. Null when the
    // window's monitor is not listed, which makes windowRect return null and the
    // tile fall back to full width rather than throwing.
    function monitor(window) {
        if (!compositor || !compositor.monitors) return null
        let monitors = Array.from(compositor.monitors)
        if (window && window.monitor && monitors.indexOf(window.monitor) >= 0) return window.monitor
        return monitors.length > 0 ? monitors[0] : null
    }
}
