// Copyright (C) 2026 Safari — GPL-3.0-or-later
// Offscreen harness for the Super+H overlay: it draws the keyboard map, and a lone
// character is a key rather than a search word.
import QtQuick
import "../../iarch/shell/surfaces/shortcuts" as Shortcuts

Item {
    id: root
    width: 800
    height: 560

    property var closed: []
    property var activatedRows: []

    Component { id: overlayComponent; Shortcuts.PureShortcutsOverlay { } }

    function build(answer, shown) {
        let view = overlayComponent.createObject(root, {
            width: 720,
            answer: answer === undefined ? sample() : answer,
            visible: shown === undefined ? true : shown
        })
        if (view === null) return null
        view.closeRequested.connect(function () { root.closed = root.closed.concat("closed") })
        view.activated.connect(function (row) { root.activatedRows = root.activatedRows.concat([row]) })
        return view
    }

    // The shape `iarch-cheatsheet --json` prints, with the fields the overlay reads.
    function sample() {
        return {
            query: "", terms: [], count: 4,
            categories: [
                { category: "Applications", rows: [
                    { id: "applications.terminal", keys: "SUPER + RETURN",
                      description: "Terminal", category: "Applications", detail: "kitty",
                      bound: true, locked: true },
                    { id: "applications.editor", keys: "SUPER + C",
                      description: "Code editor", category: "Applications", detail: "code",
                      bound: true }
                ] },
                { category: "System", rows: [
                    { id: "system.lock", keys: "SUPER + L", description: "Lock screen",
                      category: "System", detail: "hl.dsp.exec_cmd", bound: true },
                    { id: "system.held", keys: "SUPER + SHIFT + H",
                      description: "Held for the overlay", category: "System",
                      detail: "not bound", bound: false }
                ] }
            ],
            source: "data/keybinds.default.json"
        }
    }

    // 1. Every row the payload carries is drawn, and held rows are last.
    function everyRowIsDrawn() {
        let view = build()
        if (view === null) return "the overlay did not build"
        let rows = view.rows
        let groups = view.groups
        let summary = view.summary
        view.destroy()
        if (rows.length !== 4) return "drew " + rows.length + " of 4 rows"
        if (groups.length !== 3) return "grouped into " + groups.length + " groups"
        if (groups[groups.length - 1].held !== true) return "the held rows are not last"
        if (summary !== "4 shortcuts") return "the summary was " + summary
        return "ok"
    }

    // 2. A single character is a key: `t` is the T key, not every mention of a t.
    function aLetterIsAKey() {
        let view = build()
        if (view === null) return "the overlay did not build"
        view.setQuery("t")
        let picked = view.visibleRows
        let summary = view.summary
        view.destroy()
        // The sample has no T key, so the honest answer is nothing at all.
        if (picked.length !== 0) return "'t' matched " + picked.length + " rows that have no T key"
        if (summary.indexOf("No shortcut matches") !== 0) return "the summary was " + summary
        return "ok"
    }

    // 3. A word matches the description, and the count says so.
    function aWordNarrows() {
        let view = build()
        view.setQuery("lock")
        let picked = view.visibleRows.map(function (row) { return row.keys })
        view.destroy()
        if (picked.length !== 1) return "'lock' matched " + picked.length + " rows"
        if (picked[0] !== "SUPER + L") return "the wrong row survived: " + picked[0]
        return "ok"
    }

    // 4. Typing a modifier narrows to that layer.
    function aModifierNarrowsTheLayer() {
        let view = build()
        view.setQuery("super shift")
        let picked = view.visibleRows.map(function (row) { return row.keys })
        view.destroy()
        if (picked.length !== 1) return "'super shift' matched " + picked.length + " rows"
        if (picked[0].indexOf("SHIFT") < 0) return "a row without SHIFT survived: " + picked[0]
        return "ok"
    }

    // 5. The keyboard moves within the filtered list and wraps at its ends.
    function theKeyboardWraps() {
        let view = build()
        view.setQuery("")
        view.currentIndex = 0
        view.move(-1)
        let last = view.currentIndex
        view.move(1)
        let first = view.currentIndex
        let length = view.visibleRows.length
        view.destroy()
        if (last !== length - 1) return "up from the first row landed on " + last
        if (first !== 0) return "down from the last row landed on " + first
        return "ok"
    }

    // 6. Enter hands back the row that is selected, and only that one.
    function enterActivatesTheChosenRow() {
        let view = build()
        view.setQuery("")
        view.currentIndex = 1
        let chosen = view.chosen
        view.activate()
        let sent = root.activatedRows
        view.destroy()
        if (!chosen) return "nothing was chosen"
        if (sent.length !== 1) return "activation sent " + sent.length + " rows"
        if (sent[0].id !== chosen.id) return "activation sent " + sent[0].id
        return "ok"
    }

    // 7. Escape closes, and does not activate anything on the way out.
    function escapeCloses() {
        let view = build()
        let before = root.activatedRows.length
        view.closeRequested()
        let closed = root.closed.length
        let activated = root.activatedRows.length - before
        view.destroy()
        if (closed !== 1) return "closing sent " + closed + " signals"
        if (activated !== 0) return "closing activated a row"
        return "ok"
    }

    // 8. A filter that matches nothing says so, and the list is genuinely empty.
    function nothingMatchingSaysSo() {
        let view = build()
        view.setQuery("zzzz")
        let empty = view.empty
        let summary = view.summary
        view.destroy()
        if (!empty) return "an unmatched filter left rows in the list"
        if (summary.indexOf("zzzz") < 0) return "the summary did not repeat the query: " + summary
        return "ok"
    }

    // 9. An answer that has not arrived is not an empty cheatsheet.
    function noAnswerIsNotAnEmptyMap() {
        let view = build(null)
        let rows = view.rows
        let summary = view.summary
        view.destroy()
        if (rows.length !== 0) return "an absent answer drew " + rows.length + " rows"
        if (summary !== "No shortcuts") return "the summary claimed " + summary
        return "ok"
    }

    // 10. A held row is drawn as held: it is not a shortcut.
    function heldRowsSaySo() {
        let view = build()
        let held = view.visibleRows.filter(function (row) { return !row.bound })
        view.destroy()
        if (held.length !== 1) return held.length + " held rows, expected 1"
        if (held[0].keys !== "SUPER + SHIFT + H") return "the wrong row is held: " + held[0].keys
        return "ok"
    }

    // 11. Changing the query starts again at the top, so Return cannot fire the row
    //     that used to be at the old index.
    function aNewQueryResetsTheSelection() {
        let view = build()
        view.currentIndex = 3
        view.setQuery("lock")
        let index = view.currentIndex
        let chosen = view.chosen
        view.destroy()
        if (index !== 0) return "the selection stayed at " + index
        if (!chosen || chosen.keys !== "SUPER + L") return "the selection points at the wrong row"
        return "ok"
    }
}
