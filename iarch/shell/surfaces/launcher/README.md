# surfaces/launcher — the search-first launcher

## Purpose

One text box that answers seven kinds of question, in two variants: a centred
panel and a top pill (the pack's `variant` field chooses; an unknown value falls
back to `centered`).

| Prefix / shape | Mode | Enter does |
| --- | --- | --- |
| `fire` | application search — fuzzy, then by launch frequency | launches |
| `2+2`, `(3+4)*2` | calculator, via `launcher_math` (parsed, never evaluated) | copies the answer |
| `5 km to mi`, `12 in in cm` | unit conversion, same parser | copies the answer |
| `:fire` | emoji from a local table | copies the character |
| `;`, `;git` | clipboard history via cliphist | restores that entry byte-for-byte |
| `?hyprland` | web search, only when an https engine template is configured | opens the URL |
| `> lock` | a system verb from the **closed** list the adapter passes in | runs it |

`>` accepts only verbs in `commands`. A verb this build does not have is a search
that finds nothing, never a run: a launcher that forwards an arbitrary word after
`>` is a way to run arbitrary words.

## Inputs

`launcher` (the `LauncherService` adapter), `variant`, `engine` (a URL containing
`{query}`; empty hides the web mode), `commands` (the closed verb list), `query`.

## Outputs

`activated(action, row)` where action is one of `launch|copy|open|run|clipboard`,
and `closeRequested()`.

## Where the decisions are

`launcher_model.js` builds the rows and owns the kind→action map, so Enter cannot
invent an action for a kind nobody mapped. The prefixes are decided in Python
(`iarch/lib/launcher_modes.py`, see `docs/DECISIONS.md` D-T3-03); the view only
displays the route it is given. Both are asserted in
`tests/test_shell_launcher_surface.py` — 46 tests.

## Verification

- `tests/qml/LauncherHarness.qml` builds both variants offscreen, checks the list
  order survives from helper to view, that Enter activates the *selected* row, and
  that an empty result set leaves Enter with nothing to do.
- The helper is exercised as a real process, so the routing the view displays is
  the routing the helper performed.
- cliphist is optional: absent, the `;` mode says "Clipboard history needs
  cliphist"; present with no history, it says "Nothing has been copied this
  session". The two are different messages on purpose.

**UNTESTED-LIVE.** No launcher has been opened on a session: no keystroke was
typed into it, nothing was launched, copied or restored, and cliphist was not
installed on the machine that built this. `docs/UNVERIFIED.md` TP-21 records the
package gap.
