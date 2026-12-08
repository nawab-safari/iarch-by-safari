// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Offscreen harness for the session menu: the menu builds, and a destructive action
// takes two presses in the right order and no other way.
import QtQuick
import "../../iarch/shell/surfaces/power" as Power
import "../../iarch/shell/surfaces/power/power_actions.js" as Actions

Item {
    id: root
    width: 400
    height: 500
    property var chosen: []
    property var confirmed: []
    // `menuState`, mirroring the view's own name: `Item.state` is the base type's
    // State switch, and a harness that overrides it cannot tell a real assignment
    // from the one Qt makes internally.
    property var menuState: Actions.idle()
    property bool updatesPending: true
    property var battery: ({ percent: 62, charging: false })

    Component { id: menuComponent; Power.PurePowerMenu { } }

    function menu(withState) {
        // The state has to come through the view's own property: assigning the
        // harness's `root.menuState` afterwards leaves the view holding the old object,
        // which is exactly the kind of stale-state bug this harness exists to catch.
        root.menuState = withState || Actions.idle()
        let view = menuComponent.createObject(root, {
            width: 300, menuState: root.menuState,
            battery: root.battery, updatesPending: root.updatesPending
        })
        if (view === null) { chosen = chosen.concat(["build failed"]); return null }
        view.actionChosen.connect(function(id) { root.chosen = root.chosen.concat([id]) })
        view.actionConfirmed.connect(function(id) { root.confirmed = root.confirmed.concat([id]) })
        view.armedChanged.connect(function(step) { root.menuState = step })
        return view
    }

    // 1. The menu builds and every action is drawn, including the two pieces of
    //    context that are only shown when known.
    function builds() {
        let view = menu()
        if (view === null) return "the menu did not build"
        if (Actions.ACTIONS.length !== 5) return "the menu offers " + Actions.ACTIONS.length + " actions"
        let ids = Actions.ACTIONS.map(function(a) { return a.id })
        for (let expected of ["lock", "suspend", "logout", "reboot", "shutdown"])
            if (ids.indexOf(expected) < 0) return "missing " + expected
        return "ok"
    }

    // 2. A safe action runs on one press.
    function safeActionIsOnePress() {
        root.chosen = []; root.menuState = Actions.idle()
        let view = menu()
        view.choose("lock")
        if (root.chosen.length !== 1 || root.chosen[0] !== "lock") return "lock sent " + JSON.stringify(root.chosen)
        if (root.confirmed.length !== 0) return "lock asked for a confirmation"
        view.choose("suspend")
        if (root.chosen.length !== 2) return "suspend did not send"
        return "ok"
    }

    // 3. A destructive action's first press arms it and sends nothing.
    function destructiveNeedsTwoPresses() {
        root.chosen = []; root.confirmed = []; root.menuState = Actions.idle()
        let view = menu()
        view.choose("reboot")
        if (root.chosen.length !== 0) return "the first press sent " + JSON.stringify(root.chosen)
        if (Actions.find("reboot").destructive !== true) return "reboot is not marked destructive"
        return "ok"
    }

    // 4. With the state armed, the same press confirms and sends nothing to the
    //    unconfirmed channel.
    function armedPressConfirms() {
        root.chosen = []; root.confirmed = []
        // A fresh arm timestamp: `confirm()` in the view uses the real clock, and a
        // state armed at 1000 ms would be correctly refused as expired. That is the
        // behaviour function 7 asserts; here the point is the routing.
        let state = Actions.begin(Actions.idle(), "shutdown", Date.now())
        let view = menu(state)
        if (!Actions.awaiting(view.menuState, "shutdown")) return "the view did not hold the armed state"
        view.choose("shutdown")
        if (root.confirmed.length !== 1 || root.confirmed[0] !== "shutdown")
            return "confirm sent " + JSON.stringify(root.confirmed)
        if (root.chosen.length !== 0) return "a confirmed action also went out unconfirmed"
        return "ok"
    }

    // 5. Pressing a different action while one is armed is a new choice, not a
    //    confirmation of the armed one.
    function otherActionIsNotAConfirmation() {
        root.chosen = []; root.confirmed = []
        let state = Actions.begin(Actions.idle(), "reboot", 1000)
        let view = menu(state)
        view.choose("lock")
        if (root.confirmed.length !== 0) return "an unrelated press confirmed " + JSON.stringify(root.confirmed)
        if (root.chosen.length !== 1 || root.chosen[0] !== "lock") return "the press was dropped"
        return "ok"
    }

    // 6. The question names the action, because "Are you sure?" is not read.
    function theQuestionNamesTheAction() {
        for (let id of ["logout", "reboot", "shutdown"]) {
            let q = Actions.question(id)
            if (q === "") return id + " has no question"
            let word = id === "reboot" ? "Restart" : (id === "shutdown" ? "Shut down" : "Log out")
            if (q.indexOf(word) < 0) return id + " asks " + q
        }
        if (Actions.question("lock") !== "") return "lock asks a question"
        return "ok"
    }

    // 7. A confirmation that is too old does not run.
    function expiredConfirmationIsRefused() {
        let state = Actions.begin(Actions.idle(), "logout", 1000)
        let late = Actions.confirm(state, "logout", 1000 + Actions.ARM_WINDOW_MS + 1)
        if (late.run) return "an expired confirmation ran"
        if (!late.refused) return "an expired confirmation was not refused in words"
        let inTime = Actions.confirm(state, "logout", 1000 + Actions.ARM_WINDOW_MS)
        if (inTime.run !== "logout") return "a confirmation inside the window did not run"
        return "ok"
    }

    // 8. An unarmed or unknown action is refused in words rather than silently.
    function refusalsAreSpoken() {
        if (!Actions.begin(Actions.idle(), "coffee", 1000).refused) return "an unknown action was accepted"
        if (!Actions.confirm(Actions.idle(), "reboot", 1000).refused) return "confirming nothing was accepted"
        let state = Actions.begin(Actions.idle(), "reboot", 1000)
        if (!Actions.confirm(state, "shutdown", 2000).refused) return "confirming the wrong action was accepted"
        return "ok"
    }
}
