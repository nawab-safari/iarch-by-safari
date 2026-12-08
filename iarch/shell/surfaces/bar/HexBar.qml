// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Bar variant "hex": a full-width dark bar whose ends and separators are angled
// cuts, with a round search button in the middle and the gauges at the right.
//
// Inputs: `blocks`, `services`, `chamfer` and the theme tokens, supplied by
// services/BarWindow.qml. Output: the bar's content, sized to its parent. The
// blocks themselves come from BarBlocks, so this file owns only the shape.
// Pure QtQuick; window placement is the adapter's job. Rendering is UNTESTED-LIVE.
pragma ComponentBehavior: Bound
import QtQuick
import "../../runtime" as Runtime
import "." as Bar

Item {
    id: root
    property var blocks: []
    property var services: ({})
    property int chamfer: 16
    signal activated(string name)

    // The bar's own shape: a hexagon, because the two ends are cut. Drawn rather
    // than clipped so the border follows the cut instead of being cropped by it.
    Canvas {
        anchors.fill: parent
        onPaint: {
            let ctx = getContext("2d"), cut = Math.max(0, Math.min(root.chamfer, width / 2, height / 2))
            ctx.reset()
            ctx.beginPath()
            ctx.moveTo(cut, 0)
            ctx.lineTo(width - cut, 0)
            ctx.lineTo(width, height / 2)
            ctx.lineTo(width - cut, height)
            ctx.lineTo(cut, height)
            ctx.lineTo(0, height / 2)
            ctx.closePath()
            ctx.fillStyle = Runtime.Theme.surface
            ctx.fill()
            ctx.strokeStyle = Runtime.Theme.outline
            ctx.lineWidth = Runtime.Theme.borderWidth
            ctx.stroke()
        }
    }

    // Separators are angled to echo the ends. They are drawn behind the blocks and
    // spaced evenly, so the shape reads as one instrument panel rather than a row
    // of unrelated widgets.
    Row {
        id: separators
        anchors.fill: parent
        anchors.leftMargin: Math.max(8, root.chamfer)
        anchors.rightMargin: Math.max(8, root.chamfer)
        Repeater {
            model: Math.max(0, root.blocks.length - 1)
            Canvas {
                width: Math.max(1, (separators.width - (root.blocks.length - 1) * Runtime.Theme.spacingMedium * 4) / Math.max(1, root.blocks.length))
                height: separators.height
                onPaint: {
                    let ctx = getContext("2d")
                    ctx.reset()
                    ctx.beginPath()
                    ctx.moveTo(0, 0)
                    ctx.lineTo(width, height / 2)
                    ctx.lineTo(0, height)
                    ctx.strokeStyle = Runtime.Theme.outline
                    ctx.lineWidth = 1
                    ctx.stroke()
                }
            }
        }
    }

    Bar.BarBlocks {
        anchors.centerIn: parent
        variant: "hex"
        blocks: root.blocks
        services: root.services
        onActivated: function(name) { root.activated(name) }
    }
}
