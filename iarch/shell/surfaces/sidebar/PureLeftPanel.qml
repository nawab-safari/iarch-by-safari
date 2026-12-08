// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The left sidebar's optional panel: media, pictures and a quote, or the assistant.
//
// Inputs: `panel` (the pack's variant), `media` (the MPRIS adapter), `pictures`
// (the adapter's already-scanned list), `quote` (the adapter's already-read list)
// and `assistant` (its own conversation state).
// Outputs: signals naming what was pressed. Every string on screen is decided in
// `left_panels.js`, where a test can read it; this file draws and asks.
//
// Pure QtQuick. UNTESTED-LIVE: no panel has been drawn on a session.
pragma ComponentBehavior: Bound
import QtQuick
import "../../runtime" as Runtime
import "../../components" as Components
import "left_panels.js" as Panels

Item {
    id: root
    property string panel: "media"
    property var media: null
    property var pictures: []
    property var quotes: []
    property var assistantState: null
    property int pictureIndex: 0
    property int quoteIndex: 0

    signal seekRequested(real seconds)
    signal toggleRequested()
    signal assistantSendRequested(string text)
    signal assistantClearRequested()

    readonly property string resolved: Panels.panel(panel)
    readonly property var pictureList: Panels.pictures(pictures)
    readonly property var currentPicture: Panels.pictureAt(pictures, pictureIndex)
    readonly property var currentQuote: Panels.quote(quotes, quoteIndex)
    readonly property var card: Panels.mediaCard(media)
    readonly property var assistant: Panels.assistant(assistantState)

    implicitWidth: 380
    implicitHeight: column.implicitHeight + Runtime.Theme.spacingMedium * 2

    Rectangle {
        anchors.fill: parent
        radius: Runtime.Theme.radiusLarge
        color: Qt.rgba(Runtime.Theme.surface.r, Runtime.Theme.surface.g,
                       Runtime.Theme.surface.b, 0.82)
        border.width: Runtime.Theme.borderWidth
        border.color: Runtime.Theme.outline
    }

    Column {
        id: column
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Runtime.Theme.spacingMedium
        spacing: Runtime.Theme.spacingMedium

        // A waveform chip and the "unhover to close" hint, which is the one piece of
        // this design a person has to be told rather than shown.
        Components.Chip { text: root.resolved === "assistant" ? "Assistant" : "Music"; active: true }
        Text {
            width: parent.width
            visible: root.resolved !== "assistant"
            text: "Unhover to close"
            textFormat: Text.PlainText
            color: Runtime.Theme.secondary
            font.family: Runtime.Theme.fontUi
            font.pixelSize: 11
        }

        // --- media, pictures and the quote -------------------------------------
        Column {
            width: parent.width
            spacing: Runtime.Theme.spacingSmall
            visible: root.resolved === "media"

            Row {
                width: parent.width
                spacing: Runtime.Theme.spacingMedium
                Components.CoverArt {
                    width: 96
                    height: 96
                    localSource: root.media && root.media.artUrl ? root.media.artUrl : ""
                }
                Column {
                    width: parent.width - 108
                    spacing: 2
                    Text {
                        width: parent.width
                        text: root.card.title
                        textFormat: Text.PlainText
                        color: Runtime.Theme.text
                        font.family: Runtime.Theme.fontUi
                        font.bold: true
                        elide: Text.ElideRight
                    }
                    Text {
                        width: parent.width
                        text: root.card.subtitle
                        textFormat: Text.PlainText
                        color: Runtime.Theme.secondary
                        font.family: Runtime.Theme.fontUi
                        font.pixelSize: 12
                        elide: Text.ElideRight
                    }
                    Text {
                        width: parent.width
                        // "Unavailable" is not "0:00": the card says when nothing
                        // measured the track length rather than inventing one.
                        text: root.card.time
                        textFormat: Text.PlainText
                        color: Runtime.Theme.text
                        font.family: Runtime.Theme.fontMono
                        font.pixelSize: 12
                    }
                    Text {
                        width: parent.width
                        visible: root.card.output.length > 0
                        text: root.card.output
                        textFormat: Text.PlainText
                        color: Runtime.Theme.secondary
                        font.family: Runtime.Theme.fontUi
                        font.pixelSize: 11
                        elide: Text.ElideRight
                    }
                }
            }

            Components.ProgressBar {
                width: parent.width
                from: 0
                to: 1
                value: root.card.progress
            }

            Row {
                width: parent.width
                spacing: Runtime.Theme.spacingSmall
                // A seek bar, not a picture of one: pressing a point asks the media
                // adapter for that second. `Panels` has already clamped the fraction.
                Item {
                    width: parent.width - 108
                    height: 32
                    Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width
                        height: 4
                        radius: 2
                        color: Runtime.Theme.outline
                        Rectangle {
                            width: parent.width * root.card.progress
                            height: parent.height
                            radius: parent.radius
                            color: Runtime.Theme.accent
                        }
                        MouseArea {
                            anchors.fill: parent
                            enabled: !!root.media && root.media.available === true && root.media.canSeek === true
                            onClicked: function (mouse) {
                                if (!root.media || !root.media.length) return
                                root.seekRequested(Math.round(mouse.x / width * root.media.length))
                            }
                        }
                    }
                }
                Components.RoundIconButton {
                    iconText: "Play"
                    enabled: !!root.media && root.media.available === true && root.media.canToggle === true
                    onClicked: root.toggleRequested()
                }
                Components.RoundIconButton {
                    iconText: "Back"
                    enabled: !!root.media && root.media.available === true && root.media.canPrevious === true
                    onClicked: root.seekRequested(0)
                }
            }

            // Pictures: a categorised list on the left, one large preview on the right.
            Text {
                width: parent.width
                text: root.pictureList.length === 0 ? "No pictures in ~/Pictures" :
                                                      "Pictures (" + root.pictureList.length + ")"
                textFormat: Text.PlainText
                color: Runtime.Theme.secondary
                font.family: Runtime.Theme.fontUi
                font.pixelSize: 12
            }
            Row {
                width: parent.width
                height: 132
                spacing: Runtime.Theme.spacingSmall
                ListView {
                    id: pictureList
                    width: parent.width * 0.42
                    height: parent.height
                    clip: true
                    model: root.pictureList
                    delegate: Item {
                        id: pictureRow
                        required property var modelData
                        required property int index
                        width: pictureList.width
                        height: pictureName.implicitHeight + 2
                        Text {
                            id: pictureName
                            width: parent.width
                            text: pictureRow.modelData.category + " · " + pictureRow.modelData.name
                            textFormat: Text.PlainText
                            color: pictureRow.index === root.pictureIndex ? Runtime.Theme.accent
                                                                         : Runtime.Theme.text
                            font.family: Runtime.Theme.fontUi
                            font.pixelSize: 11
                            elide: Text.ElideMiddle
                        }
                        MouseArea {
                            anchors.fill: parent
                            onClicked: root.pictureIndex = pictureRow.index
                        }
                    }
                }
                Components.CoverArt {
                    width: parent.width - pictureList.width - Runtime.Theme.spacingSmall
                    height: parent.height
                    // A file URL the adapter proved is inside the folder; an empty
                    // string draws the placeholder rather than nothing.
                    localSource: root.currentPicture
                                 ? "file://" + root.currentPicture.path : ""
                }
            }
            Row {
                width: parent.width
                visible: root.pictureList.length > 0
                spacing: Runtime.Theme.spacingSmall
                Components.RoundIconButton {
                    iconText: "Prev"
                    enabled: root.pictureList.length > 1
                    onClicked: root.pictureIndex = Panels.step(root.pictureIndex, root.pictureList.length, -1)
                }
                Components.RoundIconButton {
                    iconText: "Next"
                    enabled: root.pictureList.length > 1
                    onClicked: root.pictureIndex = Panels.step(root.pictureIndex, root.pictureList.length, 1)
                }
                Text {
                    width: parent.width - 108
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.currentPicture ? root.currentPicture.category : ""
                    textFormat: Text.PlainText
                    color: Runtime.Theme.secondary
                    font.family: Runtime.Theme.fontUi
                    font.pixelSize: 11
                    elide: Text.ElideRight
                }
            }
            // A picture list is a list, not a heading over an empty box: when there is
            // nothing to show, the sentence above says so and these two do not appear.

            // The quote card, with its counter. A card with no quote says why.
            Rectangle {
                width: parent.width
                height: quoteColumn.implicitHeight + Runtime.Theme.spacingMedium * 2
                radius: Runtime.Theme.radiusMedium
                color: Qt.rgba(Runtime.Theme.accent.r, Runtime.Theme.accent.g,
                               Runtime.Theme.accent.b, 0.12)
                border.width: Runtime.Theme.borderWidth
                border.color: Runtime.Theme.outline
                Column {
                    id: quoteColumn
                    anchors.top: parent.top
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.margins: Runtime.Theme.spacingMedium
                    spacing: Runtime.Theme.spacingSmall
                    Text {
                        width: parent.width
                        text: root.currentQuote.text
                        textFormat: Text.PlainText
                        color: Runtime.Theme.text
                        font.family: Runtime.Theme.fontUi
                        wrapMode: Text.WordWrap
                    }
                    Row {
                        width: parent.width
                        Text {
                            width: parent.width - 60
                            text: root.currentQuote.source
                            textFormat: Text.PlainText
                            color: Runtime.Theme.secondary
                            font.family: Runtime.Theme.fontUi
                            font.pixelSize: 11
                            elide: Text.ElideRight
                        }
                        Text {
                            text: root.currentQuote.counter
                            textFormat: Text.PlainText
                            color: Runtime.Theme.secondary
                            font.family: Runtime.Theme.fontMono
                            font.pixelSize: 11
                        }
                    }
                    MouseArea {
                        width: parent.width
                        height: 20
                        enabled: root.currentQuote.available
                        onClicked: root.quoteIndex = Panels.nextQuote(root.quoteIndex, root.quotes.length)
                    }
                }
            }
        }

        // --- the assistant -----------------------------------------------------
        Column {
            width: parent.width
            spacing: Runtime.Theme.spacingSmall
            visible: root.resolved === "assistant"

            Text {
                width: parent.width
                text: root.assistant.provider + (root.assistant.model ? " · " + root.assistant.model : "")
                textFormat: Text.PlainText
                color: Runtime.Theme.text
                font.family: Runtime.Theme.fontUi
                font.bold: true
                elide: Text.ElideRight
            }
            Text {
                width: parent.width
                // "sending to <provider>" is shown while a request is in flight, so a
                // person can always see whether anything left the machine.
                text: root.assistant.status
                textFormat: Text.PlainText
                color: root.assistant.ready ? Runtime.Theme.secondary : Runtime.Theme.error
                font.family: Runtime.Theme.fontUi
                font.pixelSize: 11
                wrapMode: Text.WordWrap
            }
            ListView {
                id: history
                width: parent.width
                height: Math.min(240, Math.max(0, root.assistant.history.length) * 46)
                clip: true
                model: root.assistant.history
                delegate: Text {
                    id: bubble
                    required property var modelData
                    width: history.width
                    text: String(modelData.role || "assistant") + ": " + String(modelData.text || "")
                    textFormat: Text.PlainText
                    color: String(modelData.role) === "user" ? Runtime.Theme.accent : Runtime.Theme.text
                    font.family: Runtime.Theme.fontUi
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }
            }
            Components.TextField {
                id: prompt
                width: parent.width
                enabled: root.assistant.ready
                placeholderText: root.assistant.ready ? "Ask… (/clear, /model)" : "No provider configured"
                onAccepted: {
                    // `/clear` is handled here rather than sent: a person typing it
                    // means "forget this conversation", and a model has no business
                    // being asked to agree.
                    if (text.trim() === "/clear") { root.assistantClearRequested(); text = ""; return }
                    if (text.trim().length === 0) return
                    root.assistantSendRequested(text)
                    text = ""
                }
            }
        }

        // --- the day: the rows the pack orders ---------------------------------
        Item {
            width: parent.width
            height: root.resolved === "day" ? dayRows.implicitHeight : 0
            visible: root.resolved === "day"
            Column {
                id: dayRows
                width: parent.width
                spacing: Runtime.Theme.spacingSmall
                Text {
                    width: parent.width
                    text: "Today"
                    textFormat: Text.PlainText
                    color: Runtime.Theme.text
                    font.family: Runtime.Theme.fontUi
                    font.bold: true
                }
            }
        }
    }
}
