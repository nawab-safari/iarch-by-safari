// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The in-session overlay: what `iarch-anim` or `iarch-doctor` answered, on screen.
//
// Inputs: `subject` ("motion" or "shell"), the parsed JSON in `report`, and `now` for
// the auto-dismiss clock. Outputs: `dismissRequested()`. It runs nothing and parses
// nothing -- every row and every state comes from `diagnostics_report.js`, so a test can
// read what the overlay will draw without an engine.
//
// Pure QtQuick. UNTESTED-LIVE: no overlay has been drawn on a session.
pragma ComponentBehavior: Bound
import QtQuick
import "../../runtime" as Runtime
import "diagnostics_report.js" as Report

Item {
    id: root
    property string subject: "motion"
    property var report: null
    property real now: 0
    // The overlay withdraws itself; a report that stays on screen becomes part of the
    // desktop and stops being read.
    property real shownAt: 0
    property int lifetimeMs: 12000

    signal dismissRequested()

    readonly property string kind: Report.kind(subject) || "motion"
    readonly property var rows: kind === "shell" ? Report.shellRows(report) : Report.motionRows(report)
    readonly property string summary: Report.summarise(rows)
    readonly property bool expiring: shownAt > 0 && now > 0 && now - shownAt >= lifetimeMs
    readonly property string heading: kind === "shell" ? "Shell status" : "Motion"
    // Whether the tool answered at all. A question with no answer is not a pass, and it
    // is not empty either: it gets a row of its own that says so.
    readonly property bool answered: report !== null && typeof report === "object"

    // Withdrawing happens once and only once, whichever way it arrives: the clock
    // running out, or a click on the overlay itself. Two paths to the same signal would
    // otherwise dismiss it twice, and a parent that closed on the first would be told
    // again about a surface it had already destroyed.
    property bool dismissed: false

    function dismiss() {
        if (root.dismissed) return
        root.dismissed = true
        root.dismissRequested()
    }

    // The normal path: `now` is fed from the parent's clock, so the deadline crossing is
    // an ordinary property change. The timer covers the other path -- an overlay created
    // from a stale answer is already past its deadline and will never see a change.
    onExpiringChanged: if (expiring) root.dismiss()

    Timer {
        interval: 0
        repeat: false
        running: root.expiring && !root.dismissed
        onTriggered: root.dismiss()
    }

    implicitWidth: 420
    implicitHeight: column.implicitHeight + Runtime.Theme.spacingMedium * 2

    Rectangle {
        anchors.fill: parent
        radius: Runtime.Theme.radiusLarge
        color: Qt.rgba(Runtime.Theme.surface.r, Runtime.Theme.surface.g,
                       Runtime.Theme.surface.b, 0.94)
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

        Row {
            width: parent.width
            spacing: Runtime.Theme.spacingSmall
            Text {
                id: headingText
                text: root.heading
                textFormat: Text.PlainText
                color: Runtime.Theme.text
                font.family: Runtime.Theme.fontUi
                font.bold: true
            }
            Text {
                text: root.summary
                textFormat: Text.PlainText
                color: Runtime.Theme.secondary
                font.family: Runtime.Theme.fontUi
                elide: Text.ElideRight
                width: parent.width - headingText.width - parent.spacing
            }
        }

        Repeater {
            model: root.rows
            delegate: Item {
                id: rowItem
                required property var modelData
                width: column.width
                height: rowText.implicitHeight + 2

                Text {
                    id: rowText
                    width: parent.width
                    textFormat: Text.PlainText
                    // The state is drawn as a word, not as a colour: a colour is exactly
                    // the thing a person with a colour-vision difference cannot read, and
                    // "Unknown" and "OK" must not differ only by hue.
                    text: {
                        var mark = rowItem.modelData.state === Report.UNKNOWN ? "?"
                                 : rowItem.modelData.state === Report.WARN ? "!" : "·"
                        return mark + "  " + rowItem.modelData.label + ": " + rowItem.modelData.detail
                    }
                    color: rowItem.modelData.state === Report.UNKNOWN ? Runtime.Theme.secondary
                         : rowItem.modelData.state === Report.WARN ? Runtime.Theme.error
                         : Runtime.Theme.text
                    font.family: Runtime.Theme.fontUi
                    wrapMode: Text.Wrap
                }
            }
        }

        // No answer is not a pass, and it is not silence either.
        Text {
            width: parent.width
            visible: !root.answered
            text: "No answer yet — the command has not run."
            textFormat: Text.PlainText
            color: Runtime.Theme.secondary
            font.family: Runtime.Theme.fontUi
            wrapMode: Text.Wrap
        }
    }

    MouseArea {
        anchors.fill: parent
        onClicked: root.dismiss()
    }
}
