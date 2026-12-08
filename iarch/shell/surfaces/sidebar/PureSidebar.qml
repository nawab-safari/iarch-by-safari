// Copyright (C) 2026 Safari — GPL-3.0-or-later
// A sidebar: grouped rows of the day (left) or of the machine (right).
//
// Inputs: `side` ("left" or "right"), the adapter's `services`, and the pack's `order`
// of group ids. Outputs: `rowRequested(id)`. It reads nothing and runs nothing: every
// string a row shows is decided in `sidebar_rows.js`, where a test can read it.
//
// Pure QtQuick. UNTESTED-LIVE: neither sidebar has been drawn on a session.
pragma ComponentBehavior: Bound
import QtQuick
import "../../runtime" as Runtime
import "sidebar_rows.js" as Rows

Item {
    id: root
    property string side: "right"
    property var services: ({})
    property var order: []
    property int maximumRows: 8
    // The pack's left variant. "day" draws the rows below; "media" and "assistant"
    // are the optional panels, which `PureLeftPanel.qml` draws beside this one. The
    // rows stay in the tree either way, so a panel that fails to load leaves a
    // sidebar with content rather than a gap.
    property string leftPanel: "day"

    signal rowRequested(string id)

    readonly property var rows: side === "left" && leftPanel !== "day" ? []
                                : Rows.rows(side, services, order).slice(0, maximumRows)
    readonly property string heading: Rows.title(side)

    implicitWidth: 300
    implicitHeight: column.implicitHeight + Runtime.Theme.spacingMedium * 2

    // The panel behind the rows, matching the control centre: a sidebar that floats
    // over the desktop needs its own surface or its text sits on a wallpaper.
    Rectangle {
        anchors.fill: parent
        radius: Runtime.Theme.radiusLarge
        color: Qt.rgba(Runtime.Theme.surface.r, Runtime.Theme.surface.g,
                       Runtime.Theme.surface.b, 0.78)
        border.width: Runtime.Theme.borderWidth
        border.color: Runtime.Theme.outline
    }

    Column {
        id: column
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Runtime.Theme.spacingMedium
        spacing: Runtime.Theme.spacingSmall

        Text {
            width: parent.width
            text: root.heading
            textFormat: Text.PlainText
            color: Runtime.Theme.text
            font.family: Runtime.Theme.fontUi
            font.bold: true
            elide: Text.ElideRight
        }

        // An empty sidebar says so rather than drawing a panel with a title and nothing
        // under it, which reads as a surface that failed to load.
        Text {
            width: parent.width
            visible: root.rows.length === 0
            text: root.side === "left" && root.leftPanel !== "day"
                  ? "The " + root.leftPanel + " panel is open below"
                  : "Nothing to show"
            textFormat: Text.PlainText
            color: Runtime.Theme.secondary
            font.family: Runtime.Theme.fontUi
        }

        Repeater {
            model: root.rows
            delegate: Item {
                id: row
                required property var modelData
                width: column.width
                height: rowColumn.implicitHeight

                Column {
                    id: rowColumn
                    width: parent.width
                    spacing: 1
                    Text {
                        width: parent.width
                        text: String(row.modelData.group || "")
                        textFormat: Text.PlainText
                        color: Runtime.Theme.secondary
                        font.family: Runtime.Theme.fontUi
                        font.pixelSize: 11
                        elide: Text.ElideRight
                    }
                    Text {
                        width: parent.width
                        // The detail is already a sentence decided in the tested module:
                        // "Unavailable", "Unknown" and "Off" are three different words
                        // there, and this line must not collapse them.
                        text: String(row.modelData.detail || "")
                        textFormat: Text.PlainText
                        color: Runtime.Theme.text
                        font.family: Runtime.Theme.fontUi
                        elide: Text.ElideRight
                        wrapMode: Text.Wrap
                        maximumLineCount: 2
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    // Only a row that names something to open is pressable; a row that
                    // reports a battery level has nowhere to go.
                    enabled: String(row.modelData.id || "").length > 0
                    onClicked: root.rowRequested(String(row.modelData.id))
                }
            }
        }
    }
}
