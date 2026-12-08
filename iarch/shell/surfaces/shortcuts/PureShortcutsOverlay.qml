// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The Super+H overlay: every shortcut, searchable, in glass.
//
// Inputs: `answer` -- the parsed `iarch-cheatsheet --json` payload, which is the same
// merged map the compositor's keybind file is rendered from -- plus `query` and
// `currentIndex` for the selection. Outputs: `closeRequested()` and
// `activated(row)` so an adapter can launch what a row runs; `rows`, `groups`,
// `summary` and `chosen` for anything that would rather draw it itself.
//
// It runs nothing and reads nothing: every row, group and sentence comes from
// `shortcut_rows.js`, so a test can read what the overlay will draw without an engine
// and assert the rule that matters without a screen. That rule is that a single
// character is a key, not a search word -- see that file.
//
// Pure QtQuick. UNTESTED-LIVE: no key has been pressed on this overlay on a session.
pragma ComponentBehavior: Bound
import QtQuick
import "../../components" as C
import "../../runtime" as Runtime
import "shortcut_rows.js" as Rows

FocusScope {
    id: root
    property var answer: null
    property string query: ""
    property int currentIndex: 0
    signal closeRequested()
    signal activated(var row)

    readonly property var rows: Rows.rowsOf(answer)
    readonly property var groups: Rows.grouped(Rows.filtered(rows, query))
    readonly property var visibleRows: {
        // The list is flat for the keyboard, even though it is drawn in groups: a
        // person pressing Down means the next line on the screen, whatever heading it
        // is under.
        let flat = []
        for (let index = 0; index < groups.length; index++) {
            flat = flat.concat(groups[index].rows)
        }
        return flat
    }
    readonly property string summary: Rows.summary(groups, query)
    readonly property var chosen: Rows.rowAt(visibleRows, currentIndex)
    readonly property bool empty: visibleRows.length === 0

    function move(delta) {
        currentIndex = Rows.moved(currentIndex, delta, visibleRows.length)
    }

    function setQuery(next) {
        query = String(next === undefined || next === null ? "" : next)
        currentIndex = 0
    }

    function activate() {
        if (chosen) root.activated(chosen)
    }

    Keys.onEscapePressed: function (event) { root.closeRequested(); event.accepted = true }
    Keys.onDownPressed: function (event) { root.move(1); event.accepted = true }
    Keys.onUpPressed: function (event) { root.move(-1); event.accepted = true }
    Keys.onTabPressed: function (event) { root.move(1); event.accepted = true }
    Keys.onBacktabPressed: function (event) { root.move(-1); event.accepted = true }
    Keys.onReturnPressed: function (event) { root.activate(); event.accepted = true }
    Keys.onEnterPressed: function (event) { root.activate(); event.accepted = true }

    implicitWidth: 720
    implicitHeight: Math.min(560, panel.implicitHeight)

    Rectangle {
        anchors.fill: parent
        radius: Runtime.Theme.radiusLarge
        color: Qt.rgba(Runtime.Theme.surface.r, Runtime.Theme.surface.g,
                       Runtime.Theme.surface.b, 0.94)
        border.width: Runtime.Theme.borderWidth
        border.color: Runtime.Theme.outline
    }

    Column {
        id: panel
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Runtime.Theme.spacingLarge
        spacing: Runtime.Theme.spacingMedium

        C.TextField {
            id: input
            width: parent.width
            placeholderText: "Search shortcuts — a single letter is a key"
            text: root.query
            focus: true
            // The overlay is a box you type into; without this the keystrokes go to
            // whatever had focus before the window opened.
            Component.onCompleted: forceActiveFocus()
            onTextChanged: root.setQuery(text)
        }

        Row {
            width: parent.width
            spacing: Runtime.Theme.spacingMedium
            Text {
                text: root.summary
                textFormat: Text.PlainText
                color: Runtime.Theme.secondary
                font.family: Runtime.Theme.fontUi
                elide: Text.ElideRight
                width: parent.width - hint.width - parent.spacing
            }
            Text {
                id: hint
                text: "Esc closes"
                textFormat: Text.PlainText
                color: Runtime.Theme.secondary
                font.family: Runtime.Theme.fontUi
            }
        }

        ListView {
            id: list
            width: parent.width
            height: Math.min(contentHeight, 400)
            clip: true
            model: root.visibleRows
            currentIndex: Math.min(root.currentIndex, Math.max(0, root.visibleRows.length - 1))
            boundsBehavior: Flickable.StopAtBounds
            // The selection is drawn by the delegate, so a list that scrolled away from
            // the chosen row would leave the keyboard acting on something off screen.
            onCurrentIndexChanged: if (currentIndex >= 0 && count > 0) positionViewAtIndex(currentIndex, ListView.Contain)

            delegate: Item {
                id: line
                required property var modelData
                required property int index
                width: list.width
                height: lineColumn.implicitHeight + Runtime.Theme.spacingSmall

                // The category heading appears on the first row of each group, so the
                // list stays one flat keyboard model and still reads as grouped.
                readonly property bool startsGroup: index === 0
                    || root.visibleRows[index - 1].category !== modelData.category

                Rectangle {
                    anchors.fill: parent
                    visible: line.index === root.currentIndex
                    radius: Runtime.Theme.radiusSmall
                    color: Qt.rgba(Runtime.Theme.accent.r, Runtime.Theme.accent.g,
                                   Runtime.Theme.accent.b, 0.18)
                }

                Column {
                    id: lineColumn
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 2

                    Text {
                        width: parent.width
                        visible: line.startsGroup
                        text: line.modelData.category
                        textFormat: Text.PlainText
                        color: Runtime.Theme.secondary
                        font.family: Runtime.Theme.fontUi
                        font.bold: true
                        font.pixelSize: 11
                    }
                    Text {
                        width: parent.width
                        // A held row says so in words: it is not a shortcut and must not
                        // be read as one, and colour alone is not a channel everybody has.
                        text: line.modelData.keys + (line.modelData.bound ? "" : "  · not bound")
                              + (line.modelData.description ? "  —  " + line.modelData.description : "")
                        textFormat: Text.PlainText
                        color: line.modelData.bound ? Runtime.Theme.text : Runtime.Theme.secondary
                        font.family: Runtime.Theme.fontUi
                        elide: Text.ElideRight
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    onClicked: {
                        root.currentIndex = line.index
                        root.activate()
                    }
                }
            }
        }

        // An empty result is a sentence, not an empty pane: an overlay with nothing in
        // it and no explanation reads as a broken window.
        Text {
            width: parent.width
            visible: root.empty
            text: root.answer === null ? "The keyboard map has not been read yet."
                                       : "Nothing matches that. Esc closes."
            textFormat: Text.PlainText
            color: Runtime.Theme.secondary
            font.family: Runtime.Theme.fontUi
            wrapMode: Text.Wrap
        }
    }
}
