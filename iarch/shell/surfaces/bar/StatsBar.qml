// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Bar variants "wide-stats" and "wide-bell": one full-width translucent bar with
// the window title at the far left, then the blocks in pack order. `wide-bell`
// differs only by carrying the notification bell with its count, which the pack
// adds to the block list; the shape is identical, so one file serves both.
//
// Inputs: `blocks`, `services`, `variant`, `translucent` (from the pack's blur
// setting). Output: the bar's content. Pure QtQuick. Rendering is UNTESTED-LIVE.
pragma ComponentBehavior: Bound
import QtQuick
import "../../runtime" as Runtime
import "." as Bar

Rectangle {
    id: root
    property var blocks: []
    property var services: ({})
    property string variant: "wide-stats"
    property bool translucent: false
    signal activated(string name)

    // The title is pinned left, the rest of the row is centred, so a long title
    // cannot shift the blocks and a block appearing cannot move the title.
    color: Runtime.Theme.surface
    opacity: root.translucent ? 0.86 : 1
    border.width: Runtime.Theme.borderWidth
    border.color: Runtime.Theme.outline

    Bar.BarBlocks {
        id: title
        anchors.left: parent.left
        anchors.leftMargin: Runtime.Theme.spacingMedium
        anchors.verticalCenter: parent.verticalCenter
        variant: root.variant
        blocks: root.blocks.indexOf("window-title") >= 0 ? ["window-title"] : []
        services: root.services
        onActivated: function(name) { root.activated(name) }
    }
    Bar.BarBlocks {
        id: middle
        anchors.centerIn: parent
        variant: root.variant
        blocks: root.blocks.filter(function(name) { return name !== "window-title" })
        services: root.services
        onActivated: function(name) { root.activated(name) }
    }
}
