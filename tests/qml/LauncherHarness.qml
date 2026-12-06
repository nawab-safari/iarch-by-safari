// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Offscreen harness for the launcher view: both variants build, the ranked list
// is built from routed input, Enter activates the selected row, and an empty
// result set never leaves Enter pointing at nothing.
import QtQuick
import "../../iarch/shell/surfaces/launcher" as Launcher
import "../../iarch/shell/surfaces/launcher/launcher_model.js" as Model

Item {
    id: root
    width: 900
    height: 700
    property var activations: []
    property int built: 0

    property var applications: [
        { id: "firefox.desktop", name: "Firefox", comment: "Web browser" },
        { id: "files.desktop", name: "Files", comment: "Browse files" }
    ]

    Component { id: launcherComponent; Launcher.PureLauncher { } }

    function make(variant) {
        let launcher = launcherComponent.createObject(root, {
            variant: variant, width: root.width, height: root.height,
            engine: "https://example.invalid/?q={query}", commands: ["lock", "reload", "suspend"]
        })
        if (launcher === null) return null
        launcher.activated.connect(function(action, row) {
            root.activations = root.activations.concat([{ action: action, title: row ? row.title : null }])
        })
        root.built++
        return launcher
    }

    function exercise() {
        let failures = []
        for (let variant of ["centered", "top-pill"]) {
            let launcher = make(variant)
            if (launcher === null) { failures.push(variant + ": did not build"); continue }
            if (launcher.variant !== variant) failures.push(variant + ": variant changed")
            if (launcher.width <= 0) failures.push(variant + ": no width")
        }
        return failures.length ? failures.join("; ") : "ok"
    }

    // The list the view shows for a routed query, from a fake adapter's results.
    function rankedApplications() {
        let launcher = make("centered")
        launcher.launcher = { available: true, results: root.applications }
        launcher.mode = "application"
        launcher.query = "fire"
        if (launcher.results.length !== 2) return "expected both rows, got " + launcher.results.length
        if (launcher.results[0].kind !== "application") return "first row kind is " + launcher.results[0].kind
        if (launcher.results[0].title !== "Firefox") return "first row is " + launcher.results[0].title
        return "ok"
    }

    // Enter on row 0 must activate row 0, with the action its kind implies.
    function enterActivatesSelected() {
        root.activations = []
        let launcher = make("centered")
        launcher.launcher = { available: true, results: root.applications }
        launcher.mode = "application"
        launcher.currentIndex = 1
        launcher.activate()
        if (root.activations.length !== 1) return "activation count " + root.activations.length
        if (root.activations[0].action !== "launch") return "action was " + root.activations[0].action
        if (root.activations[0].title !== "Files") return "activated " + root.activations[0].title
        return "ok"
    }

    // A calculator result is copied, not launched, and carries the answer.
    function calculatorCopies() {
        let rows = Model.build({ mode: "calculator", argument: "2+2" }, { answer: "4" })
        if (rows.length !== 1) return "calculator produced " + rows.length + " rows"
        let activation = Model.activation(rows, 0)
        if (!activation || activation.action !== "copy") return "calculator action was " + JSON.stringify(activation)
        if (activation.row.title !== "4") return "calculator title was " + activation.row.title
        return "ok"
    }

    // A failed evaluation says so instead of showing an empty list.
    function failedCalculationExplains() {
        let rows = Model.build({ mode: "calculator", argument: "1/0" }, { answer: "" })
        if (rows.length !== 1 || rows[0].kind !== "message") return "a failed calculation produced " + JSON.stringify(rows)
        if (!/could not be evaluated/.test(rows[0].title)) return "message was " + rows[0].title
        return "ok"
    }

    // Nothing to activate on an empty list.
    function emptyListHasNoActivation() {
        if (Model.activation([], 0) !== null) return "an empty list produced an activation"
        let rows = Model.build({ mode: "application", argument: "zzz" }, { applications: [] })
        if (rows.length !== 1 || rows[0].kind !== "message") return "no matches did not produce a message"
        if (Model.activation(rows, 0) !== null) return "a message row was activatable"
        return "ok"
    }

    // Selection never leaves the list.
    function selectionStaysInRange() {
        if (Model.move(0, -1, 3) !== 0) return "up from 0 left the list"
        if (Model.move(2, 1, 3) !== 2) return "down from the end left the list"
        if (Model.move(1, 5, 3) !== 2) return "a large step did not clamp"
        if (Model.move(0, 1, 0) !== 0) return "an empty list did not clamp"
        return "ok"
    }

    // Emoji and web rows carry what the adapter needs to copy or open.
    function emojiAndWebRows() {
        let emoji = Model.build({ mode: "emoji", argument: "fire" }, { emoji: [{ name: "fire", char: "🔥" }] })
        if (emoji.length !== 1 || emoji[0].title !== "🔥") return "emoji row was " + JSON.stringify(emoji)
        if (Model.activation(emoji, 0).action !== "copy") return "emoji was not copied"
        let web = Model.build({ mode: "web", argument: "hyprland" }, { engine: "https://example.invalid/?q={query}" })
        if (web.length !== 1 || Model.activation(web, 0).action !== "open") return "web row was " + JSON.stringify(web)
        return "ok"
    }

    // A system verb is run; an unknown one never reaches the model as "run".
    function systemRows() {
        let rows = Model.build({ mode: "system", argument: "lock" }, {})
        if (Model.activation(rows, 0).action !== "run") return "system row was " + JSON.stringify(rows)
        let empty = Model.build({ mode: "system", argument: "" }, {})
        if (empty[0].kind !== "message") return "an empty system verb produced " + JSON.stringify(empty)
        return "ok"
    }
}
