// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The media dock: cover art with a glow, title and artist, a control pill, a
// centred time readout, the spectrum full width behind the controls, and side chips.
//
// Inputs: `media` (the Media adapter), `visualizer` (the Visualizer adapter, or null),
// and `motionStyle` from the pack. Output: `toggleRequested()`, `nextRequested()`,
// `previousRequested()`, `seekRequested(seconds)`, `dismissed()`.
//
// Pure QtQuick: no Quickshell import, no direct MPRIS or cava access, no colour
// literal. UNTESTED-LIVE -- no dock has been drawn on a session.
pragma ComponentBehavior: Bound
import QtQuick
import "../../components" as C
import "../../runtime" as Runtime
import "media_format.js" as Format

Item {
    id: root
    property var media: null
    property var visualizer: null
    property string motionStyle: "slide"
    property bool open: false
    signal toggleRequested()
    signal nextRequested()
    signal previousRequested()
    signal seekRequested(real seconds)
    signal dismissed()

    readonly property bool available: !!media && media.available
    readonly property string title: available ? String(media.title || "Untitled") : "Nothing playing"
    readonly property string artist: available ? String(media.artist || "") : ""
    readonly property real position: available ? Math.max(0, media.position || 0) : 0
    readonly property real length: available ? Math.max(0, media.length || 0) : 0
    readonly property var samples: visualizer ? visualizer.samples : []
    // The time readout the pack specifies: "00:55 / 03:13", centred under the pill.
    readonly property string clock: Format.pair(position, length)

    implicitWidth: 420
    implicitHeight: 168

    Rectangle {
        id: card
        anchors.fill: parent
        radius: Runtime.Theme.radiusLarge
        color: Runtime.Theme.surface
        border.width: Runtime.Theme.borderWidth
        border.color: Runtime.Theme.outline
        // Slide up from below when it opens, fade otherwise. durationNormal is the
        // only medium duration the theme has; there is no durationMedium token.
        y: root.open ? 0 : height * 0.35
        opacity: root.open ? 1 : 0
        Behavior on y {
            NumberAnimation {
                duration: Runtime.Theme.animationsEnabled ? Runtime.Theme.durationNormal : 0
                easing.type: Runtime.Theme.easing
            }
        }
        Behavior on opacity {
            NumberAnimation {
                duration: Runtime.Theme.animationsEnabled ? Runtime.Theme.durationNormal : 0
                easing.type: Runtime.Theme.easing
            }
        }

        // The spectrum sits behind everything else, full width, so the controls read
        // against it rather than beside it.
        C.Spectrum {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.margins: Runtime.Theme.spacingSmall
            height: parent.height * 0.45
            samples: root.samples
            opacity: root.available ? 0.55 : 0.15
        }

        Row {
            id: content
            anchors.fill: parent
            anchors.margins: Runtime.Theme.spacingMedium
            spacing: Runtime.Theme.spacingMedium

            Item {
                width: 72
                height: 72
                // A glow behind the cover, drawn from the pack's accent so it follows
                // the theme instead of being an image asset.
                Rectangle {
                    anchors.centerIn: parent
                    width: parent.width + 14
                    height: parent.height + 14
                    radius: Runtime.Theme.radiusMedium
                    color: Runtime.Theme.accent
                    opacity: root.available && Runtime.Theme.animationsEnabled ? 0.18 : 0
                }
                C.CoverArt {
                    anchors.fill: parent
                    localSource: root.available ? root.media.artUrl : ""
                }
            }

            Column {
                width: content.width - 72 - controls.width - Runtime.Theme.spacingMedium * 2
                spacing: Runtime.Theme.spacingSmall / 2
                Text {
                    width: parent.width
                    text: root.title
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: Runtime.Theme.text
                    font.family: Runtime.Theme.fontUi
                    font.bold: true
                }
                Text {
                    width: parent.width
                    text: root.artist
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: Runtime.Theme.secondary
                    font.family: Runtime.Theme.fontUi
                }
                Text {
                    width: parent.width
                    text: root.clock
                    textFormat: Text.PlainText
                    horizontalAlignment: Text.AlignHCenter
                    color: Runtime.Theme.text
                    font.family: Runtime.Theme.fontMono
                }
            }

            Row {
                id: controls
                anchors.verticalCenter: parent.verticalCenter
                spacing: Runtime.Theme.spacingSmall
                C.RoundIconButton {
                    Accessible.name: "Previous track"
                    enabled: root.available && root.media.canPrevious
                    onClicked: root.previousRequested()
                }
                C.RoundIconButton {
                    // A label rather than a glyph: this repository draws no icon assets,
                    // and a triangle drawn from a Shape would be a second idea of what a
                    // play button looks like.
                    text: root.available && root.media.playing ? "Pause" : "Play"
                    Accessible.name: root.available && root.media.playing ? "Pause" : "Play"
                    enabled: root.available && root.media.canToggle
                    onClicked: root.toggleRequested()
                }
                C.RoundIconButton {
                    Accessible.name: "Next track"
                    enabled: root.available && root.media.canNext
                    onClicked: root.nextRequested()
                }
            }
        }

        // Side chips: the album, and what the player is, on the right edge.
        Column {
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: Runtime.Theme.spacingSmall
            spacing: Runtime.Theme.spacingSmall / 2
            C.Chip {
                text: root.available && root.media.album ? String(root.media.album) : "iArch"
                active: false
            }
            C.Chip {
                text: root.available ? (root.media.playing ? "Playing" : "Paused") : "Idle"
                active: root.available && root.media.playing
            }
        }
    }

    // Dismiss on click-away is the adapter's business; this reports the intent.
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.MiddleButton
        onClicked: root.dismissed()
    }
}
