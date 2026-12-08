// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The on-screen display shared by every small popup: volume, microphone,
// brightness, caps lock, keyboard layout, the colour picker's result and the
// screenshot confirmation.
//
// Inputs: `osd` (the adapter's `state` and `now`), `motionStyle`. Output: nothing —
// this surface only draws. Asking for a popup is the adapter's business, and what
// each change means is in `osd_state.js`.
//
// Pure QtQuick. UNTESTED-LIVE: no OSD has been drawn on a session.
pragma ComponentBehavior: Bound
import QtQuick
import "../../components" as C
import "../../runtime" as Runtime
import "osd_state.js" as Osd

Item {
    id: root
    property var osd: null
    property string motionStyle: "fade"

    // Named `osdState`, not `state`: `Item.state` is a real property of the base type
    // that Qt uses to switch State objects, and a property of the same name is an
    // override. This surface never uses the base one -- it holds the adapter's state
    // object -- so the name only made the two indistinguishable in a warning list.
    readonly property var osdState: osd ? osd.state : null
    readonly property bool shown: osd ? Osd.visible(osdState, osd.now) : false
    readonly property string text: Osd.describe(osdState)
    readonly property var gaugeValue: Osd.gauge(osdState)
    readonly property bool hasGauge: gaugeValue !== null

    implicitWidth: 280
    implicitHeight: 64
    visible: shown || opacity > 0.01
    opacity: shown ? 1 : 0
    y: shown ? 0 : 8

    Behavior on opacity {
        NumberAnimation {
            duration: Runtime.Theme.animationsEnabled ? Runtime.Theme.durationFast : 0
            easing.type: Runtime.Theme.easing
        }
    }
    Behavior on y {
        NumberAnimation {
            duration: Runtime.Theme.animationsEnabled ? Runtime.Theme.durationFast : 0
            easing.type: Runtime.Theme.easing
        }
    }

    Rectangle {
        anchors.fill: parent
        radius: Runtime.Theme.radiusLarge
        color: Runtime.Theme.surface
        border.width: Runtime.Theme.borderWidth
        border.color: Runtime.Theme.outline
        opacity: 0.96

        Row {
            anchors.fill: parent
            anchors.margins: Runtime.Theme.spacingMedium
            spacing: Runtime.Theme.spacingMedium

            C.RingGauge {
                // A message kind has no meaningful fraction, and an empty ring
                // reads as "zero volume" rather than as "not a volume".
                width: 36
                height: 36
                visible: root.hasGauge
                value: root.hasGauge ? root.gaugeValue : 0
                label: root.text
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - (root.hasGauge ? 36 + Runtime.Theme.spacingMedium : 0)
                text: root.text
                textFormat: Text.PlainText
                elide: Text.ElideRight
                color: Runtime.Theme.text
                font.family: Runtime.Theme.fontUi
                font.bold: true
                Accessible.name: root.text
            }
        }
    }
}
