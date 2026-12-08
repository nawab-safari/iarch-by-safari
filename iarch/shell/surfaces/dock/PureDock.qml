// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The dock: the pinned applications, each with a running indicator, sized to fit.
//
// Inputs: `apps` -- `{id, name, icon, running, windows}` records the adapter builds --
// plus the icon size, gap and screen width from the pack. Outputs: `activated(id)` and
// `menuRequested(id, x, y)`. It launches nothing: what a press means is in
// `dock_geometry.js`, and running it is the adapter's business.
//
// Pure QtQuick. UNTESTED-LIVE: no dock has been drawn on a session, so the indicator
// and the hover magnification are unverified behaviour.
pragma ComponentBehavior: Bound
import QtQuick
import "../../runtime" as Runtime
import "dock_geometry.js" as Dock

Item {
    id: root
    property var apps: []
    property int iconSize: 40
    property int gap: 8
    property int screenWidth: 1920
    property bool magnify: true

    signal activated(string id)
    signal menuRequested(string id, int x, int y)

    readonly property int count: Dock.iconCount(apps, iconSize, gap, screenWidth)
    readonly property var shown: Array.isArray(apps) ? apps.slice(0, count) : []
    readonly property var slots: Dock.slots(count, iconSize, gap)
    // The dock is sized from the same arithmetic that places its icons, so it cannot
    // be narrower than the row it holds.
    implicitWidth: Dock.dockWidth(count, iconSize, gap, screenWidth)
    implicitHeight: iconSize + Dock.EDGE_PADDING * 2

    // The dock's own background: one rounded surface behind every icon rather than
    // one per icon, because a dock whose icons each have a box is a row of buttons.
    Rectangle {
        anchors.fill: parent
        radius: Runtime.Theme.radiusLarge
        color: Qt.rgba(Runtime.Theme.surface.r, Runtime.Theme.surface.g,
                       Runtime.Theme.surface.b, 0.72)
        border.width: Runtime.Theme.borderWidth
        border.color: Runtime.Theme.outline
    }

    // Clicks land on the dock and are hit-tested, not on each icon: a press in the gap
    // between two icons is then a press on nothing rather than on whichever neighbour
    // happened to own the larger MouseArea.
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: function (mouse) {
            let index = Dock.hitTest(root.slots, mouse.x)
            if (index < 0 || index >= root.shown.length) return
            let app = root.shown[index]
            if (!app) return
            if (mouse.button === Qt.RightButton) {
                root.menuRequested(String(app.id || ""), Math.round(mouse.x), Math.round(mouse.y))
                return
            }
            let action = Dock.press(app)
            if (action) root.activated(action.id)
        }
    }

    Repeater {
        model: root.shown
        delegate: Item {
            id: slotItem
            required property var modelData
            required property int index
            // Positioned from the slot arithmetic, not from a Row: a Row measures after
            // it lays out, and the dock has to know its width before it is centred.
            x: index < root.slots.length ? root.slots[index].x : 0
            y: Dock.EDGE_PADDING
            width: root.iconSize
            height: root.iconSize

            // `indicatorState`, not `state`: the delegate is an Item, and Item.state is
// the base type's, which this never meant to override.
            readonly property var indicatorState: Dock.indicator(modelData)

            Image {
                id: glyph
                anchors.fill: parent
                source: String(slotItem.modelData.icon || "")
                // A missing icon is blank rather than a broken-image box. The dock is
                // the one place a person looks to start something, and a placeholder
                // glyph there reads as an application that is broken.
                visible: status === Image.Ready
                sourceSize.width: root.iconSize
                sourceSize.height: root.iconSize
                fillMode: Image.PreserveAspectFit
                asynchronous: true
            }

            // The fallback when an icon does not load: the application's first letter,
            // which is at least the right application.
            Text {
                anchors.centerIn: parent
                visible: glyph.status !== Image.Ready
                text: String(slotItem.modelData.name || "").slice(0, 1).toUpperCase()
                color: Runtime.Theme.text
                font.family: Runtime.Theme.fontUi
                font.pixelSize: Math.max(10, root.iconSize * 0.45)
            }

            // The indicator: a dot per open window, up to three. `running` with no
            // count still draws one, because "open" must never draw as "closed".
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.top: parent.bottom
                anchors.topMargin: 2
                spacing: 2
                visible: slotItem.indicatorState.running
                Repeater {
                    model: slotItem.indicatorState.dots
                    Rectangle {
                        width: 4
                        height: 4
                        radius: 2
                        color: Runtime.Theme.accent
                    }
                }
            }

            // Hover growth. The anchor is the bottom centre so the icon grows upward,
            // which is the only direction that cannot push a neighbour sideways.
            // `hovered`, not `containsMouse`: that property is MouseArea's, and a
            // HoverHandler answered the same question with the name the compiler
            // could check, which is why it reported this instead of drawing a dock
            // whose icons never grew.
            scale: hover.hovered && root.magnify ? 1.15 : 1.0
            Behavior on scale {
                enabled: Runtime.Theme.animationsEnabled
                NumberAnimation {
                    duration: Runtime.Theme.durationFast
                    easing.type: Runtime.Theme.easing
                }
            }
            // Declared before the hover area so it sits under it in paint order and
            // draws the tooltip above the neighbouring icons.
            HoverHandler { id: hover }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.top
                anchors.bottomMargin: 4
                visible: hover.hovered
                text: String(slotItem.modelData.name || "")
                textFormat: Text.PlainText
                color: Runtime.Theme.text
                font.family: Runtime.Theme.fontUi
                font.pixelSize: 11
                z: 10
            }
        }
    }
}
