// Copyright (C) 2026 Safari — GPL-3.0-or-later
// The overview's window actions, resolved to what this Hyprland version can do.
//
// THE CONSTRAINT THIS FILE EXISTS TO STATE
// The repository pins Hyprland v0.57.2 with a Lua config, and its dispatcher tree
// (data/design/keybinds.json, read from LuaBindingsDispatchers.cpp) has no
// address-targeted window dispatcher. `hl.dsp.window.close`, `.kill` and `.move`
// all act on the *focused* window; the legacy `address:0x…` forms are a hyprctl
// spelling this version's config provider does not use. So an action on a window
// that is not focused is two steps, not one: focus it, then act. That is exactly
// what a person does by hand, and it is what these functions return.
//
// Inputs: a tracked window (the compositor's own model object), a workspace number
// and the action name. Outputs: a list of steps, or a reason the request cannot be
// honoured. Nothing here talks to the compositor -- it produces the calls and the
// adapter makes them, which is why the menu can be tested with a fake at all.

//: Hyprland addresses windows as `0x` followed by lowercase hex.
//: Quickshell exposes that string on a toplevel's `address` property.
var ADDRESS = /^0x[0-9a-f]{1,16}$/

//: The actions the context menu offers, in the order it shows them. "Close" is the
//: wording Part 3 uses; the dispatcher behind it is `window.close`, which asks the
//: window to close rather than killing it -- the force-close is a separate key
//: (Super+Shift+Q) for the window that ignores the request.
var ACTIONS = ["close", "focus", "dump-to", "swap-with"]

function validWorkspace(value) { return Number.isInteger(value) && value >= 1 && value <= 10 }

function addressOf(window) {
    if (!window) return null
    var address = window.address
    return typeof address === "string" && ADDRESS.test(address) ? address : null
}

//: Whether the compositor's model says this window currently has focus. Used to
//: decide whether the focusing step is needed, not to guess it.
function isFocused(compositor, window) {
    if (!compositor || !window) return false
    var active = compositor.activeWindow
    if (active === window) return true
    var mine = addressOf(window), theirs = addressOf(active)
    return mine !== null && mine === theirs
}

//: Resolve one request into the calls that carry it out.
//: `{ steps: ["focus", "close"] }` or `{ reason: "…" }`. A caller that gets a
//: reason can say why a window could not be closed instead of doing nothing.
function resolve(action, window, workspace, compositor) {
    if (ACTIONS.indexOf(action) < 0) return { reason: "unknown action" }
    if (addressOf(window) === null) return { reason: "window has no usable address" }
    var focusNeeded = !isFocused(compositor, window)
    // Focusing first is the whole point: without it `close` acts on whatever the
    // person last looked at, which on an overview screen is not the tile they
    // right-clicked.
    var steps = focusNeeded ? ["focus"] : []
    if (action === "close") return { steps: steps.concat(["close"]) }
    if (action === "focus") return { steps: ["focus"] }
    if (!validWorkspace(workspace)) return { reason: "workspace out of range" }
    if (action === "dump-to") return { steps: steps.concat(["move " + workspace]) }
    return { steps: steps.concat(["swap " + workspace]), paired: true }
}

//: "Swap windows with workspace N" is two moves: this window goes to N, and every
//: window already on N comes here. Returned as two lists so the caller can send
//: them in an order it controls, and capped because a tile never shows more.
function swapWith(window, workspace, windowsOnTarget, origin) {
    if (addressOf(window) === null || !validWorkspace(workspace) || !validWorkspace(origin)) return null
    var moving = []
    if (Array.isArray(windowsOnTarget)) {
        for (var i = 0; i < windowsOnTarget.length && moving.length < 32; ++i) {
            var other = addressOf(windowsOnTarget[i])
            if (other !== null && other !== addressOf(window)) moving.push(windowsOnTarget[i])
        }
    }
    // The window being swapped out goes last: once it has moved, the compositor has
    // no reason to keep focus on the workspace the others still have to leave.
    return { outgoing: moving, incomingWorkspace: workspace, outgoingWorkspace: origin }
}

//: Whether a middle-click on a window should close it.
function middleClickCloses(window) { return addressOf(window) !== null }

if (typeof module !== "undefined" && module.exports)
    module.exports = { ACTIONS: ACTIONS, ADDRESS: ADDRESS, resolve: resolve, swapWith: swapWith,
                       middleClickCloses: middleClickCloses, addressOf: addressOf, isFocused: isFocused }
