# Shortcut overlay

## Purpose

`Super+H` has drawn the keyboard map in a terminal since Part 7 — `iarch-cheatsheet`,
with a filter, falling back to a notification and then to stderr. This surface is the
same map in glass: a panel with a box you type into, every bind grouped by category,
closed with Escape. It is the one thing Part 7 reserved that had not been built.

It draws; it does not read. `iarch/shell/services/Shortcuts.qml` runs
`iarch-cheatsheet --json` and hands the parsed answer here, and `shortcut_rows.js`
decides every row, group and sentence. That split is what lets the surface be tested
offscreen, and it means the overlay reads the terminal overlay's own answer rather than
the keybind record again: **one merged map**, rendered for the compositor, printed for
the terminal, drawn here. Two readings of the record could disagree about what a key
does; one cannot.

## Inputs

- `answer`: the parsed `iarch-cheatsheet --json` payload — `{query, terms,
  categories:[{category, rows}], count, source}` — or `null` when there is none. `null`
  is drawn as "the keyboard map has not been read yet", never as an empty cheatsheet.
- `query`, `currentIndex`: the filter and the keyboard selection, owned by the parent.

## Outputs

- `rows`: every row, flat, in the record's order.
- `groups`: the same rows grouped, empty categories dropped, everything held last as
  **Held but not bound** — a reserved key is not a shortcut and must not look like one.
- `visibleRows`: the groups flattened for the keyboard, so Down means the next line on
  the screen whatever heading it is under.
- `summary`: one line, `4 shortcuts` / `1 shortcut matching "lock"` /
  `No shortcut matches "zzzz"`.
- `chosen`: the row Return would activate, clamped to a real row or `null`.
- `closeRequested()` and `activated(row)`.

## The rule this file exists for

**A single character is a key, not a search word.** Type `t` on a cheat sheet and you
mean the T key. Matching every row whose description happens to contain a `t` answers
`super t` with most of the map, which is the one reply a cheat sheet must never give.
The terminal overlay learned that first; `matches()` here runs the same rule. Terms
longer than one character match the keys, the description, the category, the id or the
action, and they are **anded**, so a second word narrows.

## What is not here

No execution. Activating a row closes the overlay: the shell does not press a shortcut
for you, and a row is a description of a bind, not a command. The bind it describes is
already in the compositor's map — press it there.

## Status

Pure QtQuick, no Quickshell import, so it builds and is driven offscreen in
`tests/qml/ShortcutsHarness.qml`. **UNTESTED-LIVE:** no key has opened this overlay on a
session. `UI-02` in [UNVERIFIED.md](../../../../docs/UNVERIFIED.md) says exactly what is
missing — layer-shell placement, keyboard focus on a real compositor, and whether the
panel takes the first keystroke.
