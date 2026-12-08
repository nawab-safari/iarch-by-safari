// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The bar, whichever of the five variants the active pack selects. This is the
// only file the adapter needs to know about.
//
// Inputs: `variant` from layout.json, `blocks` already resolved by
// services/bar_layout.js, `services`, and geometry from geometry.js. Output: the
// selected variant, filling the item, with `activated(name)` for every click.
// Pure QtQuick: no Quickshell import, so qmllint and the offscreen harness load it
// without a compositor. Window placement, layer-shell and live data are the
// adapter's job (services/BarWindow.qml) and are UNTESTED-LIVE.
pragma ComponentBehavior: Bound
import QtQuick
import "../../runtime" as Runtime

Item {
    id: root
    property string variant: "wide-bell"
    property var blocks: []
    property var services: ({})
    property bool translucent: false
    signal activated(string name)

    readonly property var knownVariants: ["hex", "pills", "center", "wide-stats", "wide-bell"]
    // An unknown variant falls back to the widest one rather than to an empty bar:
    // a pack with a typo should look wrong, not vanish.
    readonly property string resolved: knownVariants.indexOf(variant) >= 0 ? variant : "wide-bell"

    Loader {
        anchors.fill: parent
        sourceComponent: root.resolved === "hex" ? hex :
                         root.resolved === "pills" ? pills :
                         root.resolved === "center" ? center : stats
    }

    Component {
        id: hex
        HexBar {
            blocks: root.blocks
            services: root.services
            chamfer: Runtime.Theme.chamfer
            onActivated: function(name) { root.activated(name) }
        }
    }
    Component {
        id: pills
        PillsBar {
            blocks: root.blocks
            services: root.services
            gap: Runtime.Theme.spacingMedium
            onActivated: function(name) { root.activated(name) }
        }
    }
    Component {
        id: center
        CenterBar {
            blocks: root.blocks
            services: root.services
            onActivated: function(name) { root.activated(name) }
        }
    }
    Component {
        id: stats
        StatsBar {
            blocks: root.blocks
            services: root.services
            variant: root.resolved
            translucent: root.translucent
            onActivated: function(name) { root.activated(name) }
        }
    }
}
