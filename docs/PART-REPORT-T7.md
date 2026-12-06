# Part 7 report — the shortcut system

`Super+H` opens a searchable map of every key, in glass. It is built, tested offscreen, and
unproven on a session — which is the one sentence this report exists to keep honest.

| Task | State | Evidence |
| --- | --- | --- |
| One source: the record renders the Lua, the document and both overlays | Built | `iarch-keybinds generate`, `tools/render_shortcuts.py` |
| A bind without a description is refused, not skipped | Built | `iarch-keybinds check` |
| The terminal overlay, searchable, with three fallbacks | Built | `iarch/cli/iarch_cheatsheet.py`, its tests |
| The glass overlay, with a search box | Built | `surfaces/shortcuts/`, 39 tests |
| All 78 letter cells allocated, in three layers | Built | `data/design/keybinds.json -> alphabet`, `test_keybinds_alphabet.py` |
| The Shortcuts page edits the map rather than reading it | Built | `services/keybinds.py`, 27 tests |
| The recorder: press a key, read it off the compositor | **open** | `KB-16` |
| Every claim that needs a session | **open** | `KB-01`, `KB-03`, `KB-06`, `KB-11`–`KB-16`, `UI-02` |

**3,123 tests, OK, 7 skipped.** Part 7 added 66: the overlay's rules and surface (39), the
editing service (21), and the button fix (6).

---

## The two rules this part is built on

**A single character is a key, not a search word.** Type `t` on a cheat sheet and you mean
the T key. A search that matched every row whose description contains a `t` would answer
`super t` with most of the map — the one reply a cheat sheet must never give, because it is
indistinguishable from a search that works. The terminal overlay learned this first; the
glass overlay runs the same rule from the same tested file.

**The tool decides, the page asks.** A rebind means choosing a key that is not taken, and
`iarch-keybinds` already validates the whole map after a change and refuses one that would
put two binds on one key. Writing that check a second time in the settings app would be two
answers to one question, and they would disagree the day one was fixed. So the page runs the
tool and quotes it — including its refusals, which name the bind that already has the key.

## Three bugs this part found in its own work

* The editing service's `--config-home` was a level too high: the override landed in
  `<home>/iarch` while the generated Lua landed in `<home>/hypr`, two siblings a session
  never reads together. The tool's own output caught it; a test would not have.
* A refused edit kept only the tool's summary line — *"1 problem(s), nothing was changed"* —
  and dropped the line above naming the bind in the way. True, and useless. The test that
  wanted the name was right and the code was wrong.
* `_button_row` in the settings renderer connected `activated` for exactly one hard-coded
  row. Every other button any page had ever declared was drawn, looked pressable, and did
  nothing — the worst kind of dead control, because nothing on screen explains the silence.

## What is still open, and why

**The recorder** (`KB-16`). The page takes a keysym name — `E`, `RETURN`, `F5` — and the tool
refuses a name xkbcommon does not know before writing anything. Reading a combination as it
is pressed needs a window with focus plus `hyprctl`, so it is a session, not a sandbox.

**The glass overlay's focus** (`UI-02`). Eleven states are driven offscreen through a real
QML engine, and the rules are tested against the real 129-row payload in Node. What no
offscreen engine can prove: that a layer-shell panel with `keyboardFocus: Exclusive` takes
the first keystroke after the bind, and releases the keyboard when it closes.

**Every claim that needs a session** — `KB-01`, `KB-03`, `KB-06`, `KB-11` to `KB-15` — with
the reason each one is still a claim. Twenty-nine of the map's bindings carry an `unverified`
note pointing at the row that explains it, and the shipped map reports no warning at all.

## One thing that is deliberately not done

The overlay does not run a shortcut for you. Activating a row closes it: the bind is already
in the compositor's map, and a surface that pressed keys on your behalf would be a third
implementation of every one of those 129 actions.
