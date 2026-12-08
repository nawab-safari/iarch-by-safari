// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The session menu: lock, suspend, log out, restart, shut down.
//
// Inputs: `menuState` from the adapter (the object `power_actions.js` returns) and,
// for context, `battery` and `updates` — both optional, both shown only when known.
// Output: `actionChosen(id)` and `actionConfirmed(id)`; the adapter sends the IPC.
//
// A destructive action takes two presses and the second one names what it will do.
// The rule that a session-ending action is never one press comes from
// `iarch/cli/iarch_keybinds.py`, which is why the menu exists at all.
//
// Pure QtQuick. UNTESTED-LIVE: no menu has been drawn on a session.
pragma ComponentBehavior: Bound
import QtQuick
import "../../runtime" as Runtime
import "power_actions.js" as Power

Item {
    id: root
    // Named `menuState`, not `state`: `Item.state` is the base type's State
// switch, and the arm/confirm machine is not it. Callers assign this one.
    property var menuState: Power.idle()
    property var battery: null
    property bool updatesPending: false
    signal actionChosen(string id)
    signal actionConfirmed(string id)

    implicitWidth: 300
    implicitHeight: column.implicitHeight + Runtime.Theme.spacingLarge * 2

    // Both steps live here. An earlier version forwarded every press as
    // actionChosen and confirmed only when the state was already armed -- which
    // meant the first press on "Restart" told the adapter to restart, and the
    // confirmation never had a chance to exist. The view now asks the state machine
    // first and reports only a decision: `begin()` either runs a safe action or
    // arms a destructive one, and nothing reaches the adapter until `confirm()`
    // says the answer was the right one, in time.
    function choose(id) {
        // `var` is function-scoped in QML, so a `var answer` declared inside the
        // branch below is the same variable as one declared here -- hoisted, and
        // shadowable by a later `var answer` in a sibling branch without a warning.
        // Both are declared at the top so the scope says what it means.
        var answer
        var step
        if (Power.find(id) === null) return
        if (Power.awaiting(menuState, id)) {
            answer = Power.confirm(menuState, id, Date.now())
            if (answer.run) root.actionConfirmed(answer.run)
            return
        }
        step = Power.begin(Power.idle(), id, Date.now())
        if (step.run) {
            root.actionChosen(step.run)
        } else if (step.armed) {
            root.menuState = step
            root.armedChanged(step)
        }
    }
    signal armedChanged(var step)

    Rectangle {
        anchors.fill: parent
        radius: Runtime.Theme.radiusLarge
        color: Runtime.Theme.surface
        border.width: Runtime.Theme.borderWidth
        border.color: Runtime.Theme.outline

        Column {
            id: column
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            anchors.margins: Runtime.Theme.spacingLarge
            spacing: Runtime.Theme.spacingSmall

            Text {
                width: parent.width - Runtime.Theme.spacingLarge * 2
                x: Runtime.Theme.spacingLarge
                text: root.menuState && root.menuState.confirmation ? root.menuState.confirmation : "Session"
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
                color: root.menuState && root.menuState.confirmation ? Runtime.Theme.error : Runtime.Theme.secondary
                font.family: Runtime.Theme.fontUi
                font.bold: !!root.menuState.confirmation
            }

            Repeater {
                model: Power.ACTIONS
                delegate: Rectangle {
                    id: row
                    required property var modelData
                    width: column.width - Runtime.Theme.spacingLarge * 2
                    x: Runtime.Theme.spacingLarge
                    height: 40
                    radius: Runtime.Theme.radiusSmall
                    readonly property bool armed: Power.awaiting(root.menuState, row.modelData.id)
                    color: row.armed ? Runtime.Theme.error
                                     : (hover.containsMouse ? Runtime.Theme.outline : "transparent")
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.leftMargin: Runtime.Theme.spacingSmall
                        text: row.armed ? "Confirm " + Power.label(row.modelData.id).toLowerCase()
                                        : Power.label(row.modelData.id)
                        textFormat: Text.PlainText
                        color: row.armed ? Runtime.Theme.accentForeground : Runtime.Theme.text
                        font.family: Runtime.Theme.fontUi
                        Accessible.name: text
                    }
                    MouseArea {
                        id: hover
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: root.choose(row.modelData.id)
                    }
                }
            }

            // Context a person wants before choosing "Restart": how much battery is
            // left, and whether an update is waiting. Absent values are simply not
            // drawn -- a menu that guesses at a battery level is worse than a blank.
            Text {
                width: parent.width - Runtime.Theme.spacingLarge * 2
                x: Runtime.Theme.spacingLarge
                visible: root.battery !== null && typeof root.battery.percent === "number"
                text: root.battery === null ? ""
                      : "Battery " + Math.round(root.battery.percent) + "%"
                        + (root.battery.charging ? ", charging" : "")
                textFormat: Text.PlainText
                color: Runtime.Theme.secondary
                font.family: Runtime.Theme.fontUi
                font.pixelSize: 11
            }
            Text {
                width: parent.width - Runtime.Theme.spacingLarge * 2
                x: Runtime.Theme.spacingLarge
                visible: root.updatesPending
                text: "Updates are waiting to install"
                textFormat: Text.PlainText
                color: Runtime.Theme.secondary
                font.family: Runtime.Theme.fontUi
                font.pixelSize: 11
            }
        }
    }
}
