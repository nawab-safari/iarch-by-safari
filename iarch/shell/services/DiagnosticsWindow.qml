// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The transient window that holds the diagnostics overlay, alive only while there is an
// answer to read.
//
// Inputs: the adapter (`services/Diagnostics.qml`). Outputs: one panel window that shows
// the parsed answer through the pure surface and closes itself when the adapter clears
// the report.
//
// Why this is not a registry surface: it is not themed, nobody toggles it from a bar, and
// it must never be left enabled for `iarch.surface toggle` to reopen (D-2026-12-DIAG).
// UNTESTED-LIVE: layer-shell placement needs a compositor.
import QtQuick
import Quickshell
import Quickshell.Wayland
import "../runtime" as Runtime
import "../components" as C
import "../surfaces/diagnostics" as Diagnostics

PanelWindow {
    id: root
    required property var adapter
    // A report is on screen; no report and no question in flight means nothing to draw.
    readonly property bool showing: !!adapter && adapter.report !== null
    visible: root.showing

    WlrLayershell.namespace: "ishell-diagnostics"
    // Reading, not typing: the overlay must never take focus from the window underneath.
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    // Top-right, under where the notification popups appear, and it reserves nothing.
    anchors.top: true
    anchors.right: true
    margins { top: Runtime.Theme.spacingMedium; right: Runtime.Theme.spacingMedium }
    exclusiveZone: 0
    color: "transparent"
    implicitWidth: 440
    implicitHeight: overlay.implicitHeight

    // The countdown's clock. One tick a second is enough to notice a twelve-second
    // deadline, and it stops when nothing is showing.
    property double tick: Date.now()

    Timer {
        interval: 1000
        repeat: true
        running: root.showing
        onTriggered: root.tick = Date.now()
    }

    C.Surface {
        anchors.fill: parent
        surfaceStyle: Runtime.Theme.tokens.surfaceStyle
        shapeComponent: "window"
    }

    Diagnostics.PureDiagnosticsOverlay {
        id: overlay
        anchors.fill: parent
        anchors.margins: Runtime.Theme.spacingSmall
        subject: root.adapter ? root.adapter.subject : "motion"
        report: root.adapter ? root.adapter.report : null
        shownAt: root.adapter ? root.adapter.shownAt : 0
        lifetimeMs: root.adapter ? root.adapter.lifetimeMs : 12000
        now: root.tick
        onDismissRequested: if (root.adapter) root.adapter.dismiss()
    }
}
