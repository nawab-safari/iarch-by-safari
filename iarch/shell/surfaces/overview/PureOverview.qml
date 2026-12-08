// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The workspace overview: full-screen, opened with Super+Tab, closed with Esc.
//
// Inputs: `compositor` (read-only adapter), `launcher` (optional, for the app
// search results), `variant` ("grid-bordered" or "grid-plain") and `motionStyle`
// ("scale" or "slide") from the pack. Output: compositor requests through the
// adapter and nothing else -- this file never calls Hyprland itself, so a fake
// compositor drives it in tests. Pure QtQuick. Rendering is UNTESTED-LIVE.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import "../../components" as C
import "../../runtime" as Runtime
import "../../runtime/workspace_state.js" as Spaces
import "window_actions.js" as Actions

FocusScope {
    id: root
    property var compositor: null
    property var launcher: null
    property string variant: "grid-plain"
    property string motionStyle: "scale"
    property int selected: 1
    property string query: ""
    property var menuWindow: null
    property string chooserAction: ""
    signal closeRequested()
    signal actionRequested(string dispatcher, var window, int workspace)

    readonly property bool available: !!compositor && compositor.available === true
    readonly property var windows: available ? Array.from(compositor.windows).filter(function(w) { return !!w }) : []
    readonly property var matches: query.length === 0 ? [] : windows.filter(function(window) {
        let needle = root.query.toLocaleLowerCase()
        let title = String(window.title || "").toLocaleLowerCase()
        let appId = String(window.wayland && window.wayland.appId || "").toLocaleLowerCase()
        return title.indexOf(needle) >= 0 || appId.indexOf(needle) >= 0
    }).slice(0, 24)

    function open() {
        if (available && compositor.focusedWorkspace) selected = compositor.focusedWorkspace.id
        visible = true
        forceActiveFocus()
        search.forceActiveFocus()
    }
    function move(direction) {
        let next = Spaces.select(selected, direction)
        if (next !== null) selected = next
    }
    function activateWorkspace(id) {
        if (available && compositor.requestWorkspace(id)) root.closeRequested()
    }
    function activateWindow(window) {
        if (available && compositor.focusWindow(window)) root.closeRequested()
    }

    // Every menu action goes through window_actions.js, which returns the steps in
    // the order this compositor needs them. The adapter performs them; nothing here
    // builds a command string.
    function requestAction(action) {
        let window = menuWindow
        menu.close()
        if (!window) return
        // "Dump" and "swap" need a target that does not exist yet: focus the window
        // now, then ask which workspace. Resolving the move here would emit it twice,
        // once with the number the chooser has not supplied and once after it has.
        if (action === "dump-to" || action === "swap-with") {
            if (!Actions.addressOf(window)) {
                root.actionRequested("refused: window has no usable address", window, 0)
                return
            }
            if (!Actions.isFocused(compositor, window)) root.actionRequested("focus", window, 0)
            chooserAction = action
            chooser.title = action === "dump-to" ? "Dump windows to workspace" : "Swap windows with workspace"
            chooser.excluded = window.workspace && window.workspace.id ? window.workspace.id : 0
            chooser.open()
            return
        }
        let resolution = Actions.resolve(action, window, selected, compositor)
        if (!resolution.steps) { root.actionRequested("refused: " + resolution.reason, window, 0); return }
        for (let step of resolution.steps) {
            if (step === "focus") root.actionRequested("focus", window, 0)
            else if (step === "close") root.actionRequested("close", window, 0)
            else root.actionRequested(step, window, 0)
        }
    }

    // The chosen workspace is re-validated here rather than trusted: the chooser
    // only offers 1..10, but a queued click can arrive after the window it belonged
    // to has gone, and a compositor request for workspace 11 is not a harmless one.
    function applyChooser(workspace) {
        if (!menuWindow) return
        if (!Number.isInteger(workspace) || workspace < 1 || workspace > 10) {
            root.actionRequested("refused: workspace out of range", menuWindow, 0)
            chooserAction = ""
            return
        }
        if (chooserAction === "dump-to") root.actionRequested("move", menuWindow, workspace)
        else if (chooserAction === "swap-with") root.actionRequested("swap", menuWindow, workspace)
        chooserAction = ""
    }

    visible: false
    focus: true
    Keys.onEscapePressed: function(event) { root.closeRequested(); event.accepted = true }
    Keys.onLeftPressed: function(event) { root.move("left"); event.accepted = true }
    Keys.onRightPressed: function(event) { root.move("right"); event.accepted = true }
    Keys.onUpPressed: function(event) { root.move("up"); event.accepted = true }
    Keys.onDownPressed: function(event) { root.move("down"); event.accepted = true }
    Keys.onReturnPressed: function(event) { root.activateWorkspace(root.selected); event.accepted = true }

    // Theme motion for open and close: scale and fade, or slide down. Both read the
    // duration from Theme, and both are skipped under reduce-motion.
    opacity: 0
    scale: 0.96
    states: State {
        name: "open"; when: root.visible
        PropertyChanges { target: root; opacity: 1; scale: 1; y: 0 }
    }
    transitions: Transition {
        enabled: Runtime.Theme.animationsEnabled
        NumberAnimation {
            properties: "opacity,scale,y"
            duration: Runtime.Theme.durationNormal
            easing.type: Runtime.Theme.easing
        }
    }

    Rectangle {
        anchors.fill: parent
        color: Runtime.Theme.background
        opacity: 0.94
    }

    Column {
        anchors.fill: parent
        anchors.margins: Runtime.Theme.spacingLarge
        spacing: Runtime.Theme.spacingMedium

        C.SearchPill {
            id: search
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(480, parent.width)
            maximumLength: 128
            onTextChanged: {
                root.query = text
                if (root.launcher) root.launcher.search(text)
            }
            Keys.onDownPressed: function(event) { grid.forceActiveFocus(); event.accepted = true }
        }

        Text {
            width: parent.width
            visible: !root.available
            height: visible ? implicitHeight : 0
            text: "Compositor unavailable"
            textFormat: Text.PlainText
            color: Runtime.Theme.secondary
            font.family: Runtime.Theme.fontUi
        }

        Flow {
            id: results
            width: parent.width
            visible: root.query.length > 0 && root.matches.length > 0
            height: visible ? Math.min(implicitHeight, parent.height * 0.2) : 0
            spacing: Runtime.Theme.spacingSmall
            Repeater {
                model: root.matches
                Item {
                    id: chipHost
                    required property var modelData
                    width: chip.implicitWidth
                    height: chip.implicitHeight
                    C.Chip {
                        id: chip
                        text: String(chipHost.modelData.title || "Untitled").slice(0, 60)
                    }
                    MouseArea {
                        anchors.fill: parent
                        onClicked: root.activateWindow(chipHost.modelData)
                    }
                }
            }
        }

        OverviewGrid {
            id: grid
            width: parent.width
            height: Math.max(0, parent.height - search.height - Runtime.Theme.spacingMedium * 2 - results.height)
            compositor: root.compositor
            variant: root.variant
            selected: root.selected
            windowFilter: root.query.length > 0 ? function(window) {
                return root.matches.indexOf(window) >= 0
            } : null
            onWorkspaceActivated: function(id) { root.selected = id; root.activateWorkspace(id) }
            onWindowActivated: function(window) { root.activateWindow(window) }
            onWindowMenuRequested: function(window) {
                root.menuWindow = window
                menu.open()
            }
            onWindowDropped: function(window, workspace) { root.actionRequested("move", window, workspace) }
        }
    }

    // The right-click menu. Part 3 names three entries; "Focus" is separate from a
    // left click only because a menu is where a person looks when a click did not do
    // what they wanted.
    Popup {
        id: menu
        width: 220
        padding: Runtime.Theme.spacingSmall
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        background: Rectangle {
            color: Runtime.Theme.background
            radius: Runtime.Theme.radiusSmall
            border.width: Runtime.Theme.borderWidth
            border.color: Runtime.Theme.outline
        }
        contentItem: Column {
            spacing: 2
            Repeater {
                model: [{ key: "close", label: "Close" },
                        { key: "focus", label: "Focus" },
                        { key: "dump-to", label: "Dump windows to workspace" },
                        { key: "swap-with", label: "Swap windows with workspace" }]
                Rectangle {
                    id: entry
                    required property var modelData
                    width: 200
                    height: 28
                    radius: Runtime.Theme.radiusSmall
                    color: entryMouse.containsMouse ? Runtime.Theme.surface : "transparent"
                    Text {
                        anchors.fill: parent
                        anchors.leftMargin: Runtime.Theme.spacingSmall
                        text: entry.modelData.label
                        textFormat: Text.PlainText
                        color: Runtime.Theme.text
                        font.family: Runtime.Theme.fontUi
                        verticalAlignment: Text.AlignVCenter
                    }
                    MouseArea {
                        id: entryMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: root.requestAction(entry.modelData.key)
                    }
                }
            }
        }
    }

    WorkspaceChooser {
        id: chooser
        onChosen: function(workspace) { root.applyChooser(workspace) }
    }

    onVisibleChanged: if (visible) search.forceActiveFocus()
}
