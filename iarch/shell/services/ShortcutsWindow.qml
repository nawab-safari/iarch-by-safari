// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The transient window that holds the Super+H overlay, alive only while it is open.
//
// Inputs: the adapter (`services/Shortcuts.qml`). Outputs: one panel window that draws
// the keyboard map through the pure surface and closes on Escape.
//
// Why this is a transient window rather than a registry surface: it is not themed,
// nobody toggles it from a bar, and a layer-shell window left `enabled` in the registry
// could be reopened by `iarch.surface toggle` long after it was closed. It is created
// while it is open and destroyed when it is not (D-2026-12-DIAG, D-T7-01).
//
// This one is a *full* layer, not an overlay strip: the cheatsheet is a page you read
// and type into, so it takes the whole output and it takes the keyboard.
// UNTESTED-LIVE: layer-shell placement and focus need a compositor.
import QtQuick
import Quickshell
import Quickshell.Wayland
import "../runtime" as Runtime
import "../components" as C
import "../surfaces/shortcuts" as ShortcutsSurface

PanelWindow {
    id: root
    required property var adapter
    visible: !!adapter && adapter.open

    WlrLayershell.namespace: "ishell-shortcuts"
    // The one surface in this shell that must take the keyboard: it is a search box.
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
    anchors.top: true
    anchors.bottom: true
    anchors.left: true
    anchors.right: true
    exclusiveZone: -1
    color: "transparent"

    // The scrim: the map is read against the desktop, and a busy wallpaper behind a
    // page of text is the one thing that makes it unreadable.
    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(Runtime.Theme.background.r, Runtime.Theme.background.g,
                       Runtime.Theme.background.b, 0.55)
        MouseArea {
            anchors.fill: parent
            onClicked: if (root.adapter) root.adapter.close()
        }
    }

    C.Surface {
        anchors.fill: parent
        surfaceStyle: Runtime.Theme.tokens.surfaceStyle
        shapeComponent: "window"
        opacity: 0
        NumberAnimation on opacity {
            running: root.visible
            to: 1
            duration: Runtime.Theme.durationNormal
            easing.type: Easing.OutCubic
        }
    }

    ShortcutsSurface.PureShortcutsOverlay {
        id: overlay
        anchors.centerIn: parent
        width: Math.min(parent.width - Runtime.Theme.spacingLarge * 2, 720)
        height: Math.min(parent.height - Runtime.Theme.spacingLarge * 2, implicitHeight)
        answer: root.adapter ? root.adapter.map : null
        onCloseRequested: if (root.adapter) root.adapter.close()
        // A row is a description, not a command: this shell does not run a shortcut
        // for you. Activating one closes the overlay, which is what a person pressing
        // Return on the one they were reading wants to do next.
        onActivated: if (root.adapter) root.adapter.close()
    }
}
