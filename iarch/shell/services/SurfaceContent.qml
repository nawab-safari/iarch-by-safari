// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Minimal, read-only shell-core status view. Full surface designs belong to
// subsequent milestones. Pure QtQuick so it can be loaded without Quickshell.
// UNTESTED-LIVE: compositor geometry and real service bindings.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import "../runtime" as Runtime
import "../surfaces/notifications" as Notifications
import "../surfaces/dock" as DockSurface
import "../surfaces/sidebar" as SidebarSurface
import "../components" as Components

Item {
    id: root
    property string surfaceName: ""
    property var services: ({})
    property var surfaces: ({})
    property bool vertical: false
    property string barVariant: "default"
    property var barOrder: []
    property string overviewVariant: "grid-plain"
    // The active pack's left sidebar variant ("day", "media" or "assistant").
    property string leftPanelVariant: "day"
    signal toggleRequested(string name)
    signal closeRequested()
    readonly property var clock: services.clock || null
    readonly property var battery: services.battery || null
    readonly property var network: services.network || null
    readonly property var audio: services.audio || null
    readonly property var media: services.media || null
    readonly property var stats: services.stats || null
    readonly property var todo: services.todo || null
    readonly property var timer: services.timer || null
    readonly property var stopwatch: services.stopwatch || null
    readonly property var brightness: services.brightness || null
    readonly property var bluetooth: services.bluetooth || null
    readonly property var visualizer: services.visualizer || null
    readonly property var compositor: services.compositor || null
    readonly property string clockLabel: clock && clock.available ? clock.timeText : "Clock unavailable"
    readonly property string batteryLabel: battery && battery.available ? "Battery " + Math.round(battery.percentage * 100) + "%" : "Battery unavailable"
    readonly property string networkLabel: network && network.stateAvailable ? ("Network " + network.state + (network.ssid ? " — " + network.ssid : "")) : network && network.available ? (network.ssid || "No Wi-Fi connection") : "Network unavailable"
    readonly property string audioLabel: audio && audio.available ? (audio.muted ? "Audio muted" : "Volume " + Math.round(audio.volume * 100) + "%") : "Audio unavailable"
    readonly property string mediaLabel: media && media.available ? (media.title || "Untitled track") : "No media player"
    readonly property string cpuLabel: stats && stats.available && stats.cpuPercent >= 0 ? "CPU " + Math.round(stats.cpuPercent) + "%" : "CPU unavailable"
    readonly property string todoLabel: todo && todo.available ? "Tasks " + todo.items.length : "Tasks unavailable"
    readonly property string timerLabel: timer && timer.available ? "Timer " + Math.ceil(timer.remaining) + " s" : "Timer unavailable"
    readonly property string stopwatchLabel: stopwatch && stopwatch.available ? "Stopwatch " + Math.floor(stopwatch.elapsed) + " s" : "Stopwatch unavailable"
    readonly property string brightnessLabel: brightness && brightness.available ? "Brightness " + brightness.percent + "%" : "Brightness unavailable"
    readonly property string bluetoothLabel: bluetooth && bluetooth.available ? (bluetooth.powered ? "Bluetooth on" : "Bluetooth off") : "Bluetooth unavailable"
    readonly property string workspaceLabel: compositor && compositor.available ? "Workspaces " + compositor.workspaces.length : "Compositor unavailable"
    function rate(bytes) {
        if (typeof bytes !== "number" || !Number.isFinite(bytes) || bytes < 0) return "–"
        if (bytes >= 1048576) return (bytes / 1048576).toFixed(1) + " MiB/s"
        if (bytes >= 1024) return (bytes / 1024).toFixed(1) + " KiB/s"
        return Math.round(bytes) + " B/s"
    }

    BarView {
        anchors.fill: parent
        anchors.margins: Runtime.Theme.spacingSmall
        visible: root.surfaceName === "bar"
        vertical: root.vertical
        variant: root.barVariant
        order: root.barOrder
        surfaces: root.surfaces
        services: root.services
        onToggleRequested: function(name) { root.toggleRequested(name) }
    }
    WorkspaceGrid {
        anchors.fill: parent
        visible: root.surfaceName === "overview"
        compositor: root.compositor
        launcher: root.services.launcher || null
        variant: root.overviewVariant
        onCloseRequested: root.closeRequested()
    }
    ScrollView {
        anchors.fill: parent
        anchors.margins: Runtime.Theme.spacingLarge
        visible: root.surfaceName !== "bar" && root.surfaceName !== "overview"
        contentWidth: availableWidth
        Column {
        width: parent.width
        spacing: Runtime.Theme.spacingMedium
        Text {
            width: parent.width
            text: root.surfaceName === "sidebar-right" ? "System status" :
                  root.surfaceName === "sidebar-left" ? "Today" : root.surfaceName
            color: Runtime.Theme.text
            font.family: Runtime.Theme.fontDisplay
            font.pixelSize: 20
            elide: Text.ElideRight
        }
        // The dock, from the tested surface rather than from a placeholder label. The
        // application list is the launcher's own desktop-entry enumeration, which the
        // adapter owns; this pane only has to draw what it is handed.
        DockSurface.PureDock {
            width: parent.width
            visible: root.surfaceName === "dock"
            height: visible ? implicitHeight : 0
            apps: root.services.dockApps || []
            screenWidth: root.width
            onActivated: function (id) {
                if (root.services.launcher) root.services.launcher.launchById(id)
            }
        }
        Components.Spectrum {
            width: parent.width
            visible: root.surfaceName === "dock"
            height: visible ? implicitHeight : 0
            samples: root.visualizer ? root.visualizer.samples : []
        }
        // The two sidebars, from the tested surface. What used to be here was a flat
        // Repeater of label strings: seven on the right and four on the left, so
        // "Battery unavailable" sat in the same list as "CPU 12%" with nothing to say
        // which was which. A row now knows its group and its kind, and a missing
        // measurement says so instead of drawing a plausible zero.
        SidebarSurface.PureSidebar {
            width: parent.width
            visible: root.surfaceName === "sidebar-left" || root.surfaceName === "sidebar-right"
            height: visible ? implicitHeight : 0
            side: root.surfaceName === "sidebar-left" ? "left" : "right"
            services: root.services
            // The pack's left variant decides which panel opens. "day" is the rows;
            // "media" and "assistant" are the two optional panels Part 4 described.
            leftPanel: root.leftPanelVariant
        }
        // The optional left panel, from the tested surface. It draws the media card,
        // the categorised pictures, the quote and the assistant, and reports presses
        // to the adapter that owns them; a panel with no data says so.
        Loader {
            id: leftPanelLoader
            width: parent.width
            visible: root.surfaceName === "sidebar-left" && root.leftPanelVariant !== "day"
            // A Loader's own implicit height follows the item it loaded, so the
            // column above sizes this without reaching through `item`.
            height: visible ? implicitHeight : 0
            active: root.surfaceName === "sidebar-left" && root.leftPanelVariant !== "day"
            sourceComponent: SidebarSurface.PureLeftPanel {
                panel: root.leftPanelVariant
                media: root.media
                pictures: root.services.panels ? root.services.panels.pictures : []
                quotes: root.services.panels ? root.services.panels.quotes : []
                assistantState: root.services.panels
                                 ? ({configured: root.services.panels.assistantAvailable,
                                     provider: root.services.panels.assistantProvider,
                                     model: root.services.panels.assistantModel,
                                     sending: root.services.panels.assistantSending,
                                     history: root.services.panels.history})
                                 : null
                onToggleRequested: if (root.media && root.media.toggle) root.media.toggle()
                onSeekRequested: function (seconds) { if (root.media && root.media.seek) root.media.seek(seconds) }
                onAssistantSendRequested: function (text) {
                    if (root.services.panels && root.services.panels.send) root.services.panels.send(text)
                }
                onAssistantClearRequested: {
                    if (root.services.panels && root.services.panels.clearHistory) root.services.panels.clearHistory()
                }
            }
        }
        Repeater {
            model: root.surfaceName === "overview" ? [root.workspaceLabel] :
                   root.surfaceName === "dock" ? [root.mediaLabel] : []
            Text {
                required property string modelData
                width: parent.width
                textFormat: Text.PlainText
                text: modelData
                color: Runtime.Theme.text
                font.family: Runtime.Theme.fontUi
                elide: Text.ElideRight
            }
        }
        Text {
            width: parent.width
            visible: root.surfaceName === "sidebar-right" && !!root.network && root.network.countersAvailable
            height: visible ? implicitHeight : 0
            text: root.network ? "Network: ↓ " + root.rate(root.network.receivedPerSecond) + "  ↑ " + root.rate(root.network.transmittedPerSecond) : ""
            textFormat: Text.PlainText; color: Runtime.Theme.secondary; font.family: Runtime.Theme.fontMono
            elide: Text.ElideRight
        }
        SystemGauges {
            width: parent.width
            visible: root.surfaceName === "sidebar-right"
            height: visible ? implicitHeight : 0
            stats: root.stats
            battery: root.battery
        }
        MediaCard {
            width: parent.width
            visible: root.surfaceName === "sidebar-right" || root.surfaceName === "dock"
            height: visible ? implicitHeight : 0
            media: root.media
        }
        OverviewContent {
            width: parent.width
            visible: root.surfaceName === "overview"
            height: visible ? implicitHeight : 0
            compositor: root.compositor
        }
        Components.CalendarMonth {
            visible: root.surfaceName === "sidebar-left" && !!root.clock && root.clock.available
            height: visible ? implicitHeight : 0
            year: root.clock && root.clock.available ? root.clock.now.getFullYear() : new Date().getFullYear()
            month: root.clock && root.clock.available ? root.clock.now.getMonth() : new Date().getMonth()
        }
        ServiceControls { width: parent.width; surfaceName: root.surfaceName; services: root.services }
        AudioStreams {
            width: parent.width
            visible: root.surfaceName === "sidebar-right"
            height: visible ? implicitHeight : 0
            audio: root.audio
        }
        ServiceHealth {
            width: parent.width
            visible: root.surfaceName === "sidebar-right"
            height: visible ? implicitHeight : 0
            services: root.services
        }
        InputControls {
            width: parent.width
            visible: root.surfaceName === "sidebar-right"
            height: visible ? implicitHeight : 0
            input: root.services.inputToggles || null
            idle: root.services.idle || null
        }
        CaptureControls {
            width: parent.width
            visible: root.surfaceName === "sidebar-right"
            height: visible ? implicitHeight : 0
            screenshot: root.services.screenshot || null
            recorder: root.services.recorder || null
        }
        // The tested surface, not the inline version beside it. NotificationList drew
        // the same cards with its grouping, slicing and urgency decided in QML, where
        // none of it could be reached by a test; PureNotificationCentre asks the same
        // questions of notification_centre.js. The adapter is passed as `centre` with
        // the service's own record list, so the two cannot disagree about what arrived.
        Notifications.PureNotificationCentre {
            width: parent.width
            visible: root.surfaceName === "sidebar-right" && !!root.services.notifications
            height: visible ? implicitHeight : 0
            mode: "grouped"
            centre: root.services.notifications
                    ? { records: Array.from(root.services.notifications.notifications || []),
                        now: Date.now(), hoveredId: null, paused: false }
                    : null
            onDismissRequested: function (id) {
                if (root.services.notifications) root.services.notifications.dismissById(id)
            }
        }
        }
    }
}
