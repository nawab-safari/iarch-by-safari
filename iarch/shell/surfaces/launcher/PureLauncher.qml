// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The search-first launcher, in two variants: a centred panel and a top pill.
//
// Inputs: `launcher` (the adapter that owns the helper process), `variant`
// ("centered" or "top-pill"), `engine` (a URL template containing {query}, or
// empty to hide the web mode) and `commands` (the closed list the `>` prefix
// accepts). Output: `activated(action, row)` and `closeRequested()`; the adapter
// launches, copies or opens. Pure QtQuick. Rendering is UNTESTED-LIVE.
pragma ComponentBehavior: Bound
import QtQuick
import "../../components" as C
import "../../runtime" as Runtime
import "launcher_model.js" as Model

FocusScope {
    id: root
    property var launcher: null
    property string variant: "centered"
    property string engine: ""
    property var commands: []
    property string query: ""
    property string mode: "application"
    property string answer: ""
    property var emojiRows: []
    // null = cliphist not installed; [] = installed with nothing in it.
    property var clipboardRows: null
    property int currentIndex: 0
    signal activated(string action, var row)
    signal closeRequested()

    readonly property bool topPill: variant === "top-pill"
    readonly property var results: Model.build({ mode: mode, argument: query }, {
        answer: answer,
        emoji: emojiRows,
        clipboard: clipboardRows,
        applications: launcher && launcher.available ? launcher.results : [],
        engine: engine,
        limit: topPill ? 8 : 12
    })
    readonly property var chosen: Model.activation(results, currentIndex)

    // The adapter classifies; this view only displays what came back. Routing in
    // QML would mean two implementations of the prefixes.
    function classify() {
        // The adapter may still be starting, and a launcher whose helper is not up
        // must still open and say "Type to search" rather than throw from a handler.
        if (!launcher || typeof launcher.route !== "function") return
        launcher.route(query, commands, engine)
    }
    function onRouted(routed) {
        mode = String(routed.mode || "application")
        answer = String(routed.answer || "")
        emojiRows = []
        clipboardRows = null
        currentIndex = 0
        if (!launcher) return
        // Only the mode that was asked for is fetched: a keystroke in the app list
        // must not spawn a clipboard read.
        if (mode === "emoji" && typeof launcher.emoji === "function") launcher.emoji(routed.argument)
        if (mode === "clipboard" && typeof launcher.clipboard === "function") launcher.clipboard(routed.argument)
    }
    function onEmojiFound(rows) { if (mode === "emoji") emojiRows = rows }
    function onClipboardFound(payload) {
        if (mode !== "clipboard") return
        clipboardRows = payload && payload.available ? payload.entries : null
    }
    function move(delta) {
        currentIndex = Model.move(currentIndex, delta, results.length)
    }
    function activate() {
        if (!chosen) return
        root.activated(chosen.action, chosen.row)
    }

    visible: false
    focus: true
    Keys.onEscapePressed: function(event) { root.closeRequested(); event.accepted = true }
    Keys.onDownPressed: function(event) { root.move(1); event.accepted = true }
    Keys.onUpPressed: function(event) { root.move(-1); event.accepted = true }
    Keys.onTabPressed: function(event) { root.move(1); event.accepted = true }
    Keys.onBacktabPressed: function(event) { root.move(-1); event.accepted = true }
    Keys.onReturnPressed: function(event) { root.activate(); event.accepted = true }
    Keys.onEnterPressed: function(event) { root.activate(); event.accepted = true }

    function open() { visible = true; forceActiveFocus(); input.forceActiveFocus() }

    Connections {
        target: root.launcher
        ignoreUnknownSignals: true
        function onRouted(routed) { root.onRouted(routed) }
        function onEmojiFound(rows) { root.onEmojiFound(rows) }
        function onClipboardFound(payload) { root.onClipboardFound(payload) }
    }

    Rectangle {
        id: panel
        anchors.horizontalCenter: parent.horizontalCenter
        y: root.topPill ? Runtime.Theme.spacingMedium : Math.max(Runtime.Theme.spacingLarge, parent.height * 0.18)
        width: root.topPill ? Math.min(parent.width - Runtime.Theme.spacingLarge * 2, 720)
                            : Math.min(parent.width - Runtime.Theme.spacingLarge * 2, 560)
        height: Math.min(parent.height - y - Runtime.Theme.spacingLarge,
                         input.height + list.height + Runtime.Theme.spacingMedium * 3)
        radius: root.topPill ? height / 2 : Runtime.Theme.radiusLarge
        color: Runtime.Theme.surface
        border.width: Runtime.Theme.borderWidth
        border.color: Runtime.Theme.outline

        Column {
            anchors.fill: parent
            anchors.margins: Runtime.Theme.spacingMedium
            spacing: Runtime.Theme.spacingSmall

            C.TextField {
                id: input
                width: parent.width
                placeholderText: "Type to search"
                text: root.query
                onTextChanged: {
                    root.query = text
                    root.classify()
                    if (root.launcher && typeof root.launcher.search === "function") root.launcher.search(text)
                }
            }
            Text {
                width: parent.width
                visible: root.mode !== "application" && root.mode !== "search"
                height: visible ? implicitHeight : 0
                text: root.modeLabel()
                textFormat: Text.PlainText
                color: Runtime.Theme.secondary
                font.family: Runtime.Theme.fontUi
                font.pixelSize: 11
            }
            ListView {
                id: list
                width: parent.width
                height: Math.min(contentHeight, root.topPill ? 240 : 320)
                clip: true
                model: root.results
                boundsBehavior: Flickable.StopAtBounds
                highlightMoveDuration: Runtime.Theme.animationsEnabled ? Runtime.Theme.durationFast : 0
                currentIndex: root.currentIndex
                delegate: Rectangle {
                    id: row
                    required property var modelData
                    required property int index
                    width: list.width
                    height: 40
                    radius: Runtime.Theme.radiusSmall
                    color: list.currentIndex === row.index ? Runtime.Theme.accent : "transparent"
                    Text {
                        anchors.fill: parent
                        anchors.leftMargin: Runtime.Theme.spacingSmall
                        anchors.rightMargin: Runtime.Theme.spacingSmall
                        text: row.modelData.subtitle ? row.modelData.title + "   " + row.modelData.subtitle
                                                     : row.modelData.title
                        textFormat: Text.PlainText
                        color: list.currentIndex === row.index ? Runtime.Theme.accentForeground : Runtime.Theme.text
                        font.family: Runtime.Theme.fontUi
                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                    }
                    MouseArea {
                        anchors.fill: parent
                        onClicked: { list.currentIndex = row.index; root.activate() }
                    }
                }
            }
        }
    }

    function modeLabel() {
        if (mode === "calculator") return "Calculator"
        if (mode === "conversion") return "Unit conversion"
        if (mode === "emoji") return "Emoji"
        if (mode === "web") return "Web search"
        if (mode === "system") return "System command"
        return ""
    }
    onVisibleChanged: if (visible) input.forceActiveFocus()
}
