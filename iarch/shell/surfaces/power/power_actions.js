// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The confirmation state machine in front of a session action.
//
// Inputs: a chosen action id and the clock. Output: whether the action may run, what
// the person is asked, and what the adapter should send.
//
// Part 3 asks for a power menu with lock, logout, suspend, reboot and shutdown, and
// a confirmation in front of the destructive ones. The confirmation is the whole
// point: `iarch/cli/iarch_keybinds.py` refuses to put a session-ending action on a
// key at all ("bind the menu instead"), so whatever fires from this menu must be
// two deliberate steps and never one.
//
// So this module cannot return a runnable action for a destructive id on the first
// call. That is an invariant, not a guideline, and `tests/test_shell_power_surface.py`
// asserts it over the whole closed set.

//: Every action the menu offers, in the order it draws them. `arm` is the token the
//: second step must repeat; `destructive` decides whether a second step exists.
var ACTIONS = [
    { id: "lock", label: "Lock", destructive: false, arm: "" },
    { id: "suspend", label: "Suspend", destructive: false, arm: "" },
    { id: "logout", label: "Log out", destructive: true, arm: "logout" },
    { id: "reboot", label: "Restart", destructive: true, arm: "reboot" },
    { id: "shutdown", label: "Shut down", destructive: true, arm: "shutdown" }
]

//: How long a confirmation stays armed. Long enough to read the question and answer
//: it, short enough that a menu left open does not become a loaded gun.
var ARM_WINDOW_MS = 6000

function find(id) {
    for (var i = 0; i < ACTIONS.length; ++i) if (ACTIONS[i].id === id) return ACTIONS[i]
    return null
}

function label(id) {
    var action = find(id)
    return action ? action.label : ""
}

//: The question a destructive action asks. It names the action, because "Are you
//: sure?" is a question a person answers without reading.
function question(id) {
    var action = find(id)
    if (action === null) return ""
    if (!action.destructive) return ""
    if (id === "logout") return "Log out? Unsaved work in every window is lost."
    if (id === "reboot") return "Restart? Every application is closed and the machine reboots."
    if (id === "shutdown") return "Shut down? Every application is closed and the machine powers off."
    return "Are you sure about " + action.label + "?"
}

//: An idle state. `armed` is null when nothing is pending.
function idle() {
    return { armed: null, armedAt: 0, confirmation: "" }
}

//: Step one: the person chose an action.
//:
//: A safe action returns `{run: id}` and a destructive one returns
//: `{armed: id, confirmation: "..."}` with no `run` key at all. The absence of `run`
//: is what makes one step insufficient, so the view cannot accidentally treat an
//: armed action as a finished one.
function begin(state, id, now) {
    var action = find(id)
    if (action === null) return { refused: "that is not a session action" }
    if (!action.destructive) return { run: id }
    return {
        armed: id,
        armedAt: typeof now === "number" ? now : 0,
        confirmation: question(id)
    }
}

//: Step two: the person answered. Only the armed action can be confirmed, the token
//: has to be the one that was armed, and the answer has to arrive inside the window.
function confirm(state, id, now) {
    if (!state || typeof state !== "object" || typeof state.armed !== "string")
        return { refused: "nothing is waiting for a confirmation" }
    if (typeof id !== "string" || id !== state.armed)
        return { refused: "that is not the action being confirmed" }
    if (typeof now !== "number") return { refused: "no clock" }
    if (now - state.armedAt > ARM_WINDOW_MS) {
        return { refused: "the confirmation expired; choose the action again" }
    }
    var action = find(state.armed)
    if (action === null) return { refused: "that is not a session action" }
    // Only a destructive action is ever armed, so this is always a real run.
    return { run: action.id }
}

//: Whether the button for `id` should draw as waiting for an answer.
function awaiting(state, id) {
    return !!state && typeof state === "object" && state.armed === id
}

if (typeof module !== "undefined" && module.exports)
    module.exports = { ACTIONS: ACTIONS, ARM_WINDOW_MS: ARM_WINDOW_MS, find: find, label: label,
                       question: question, idle: idle, begin: begin, confirm: confirm,
                       awaiting: awaiting }
