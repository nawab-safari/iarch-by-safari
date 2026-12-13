# UI review — the checklist, and what was actually reached

The brief's task 8 asks for a review checklist covering spacing, 4.5:1 contrast, focus
rings, keyboard access, RTL and HiDPI. This document is that checklist, and it is written
so that every line says one of three things rather than "looks good":

* **Checked, by reading** — a record, a test or a stylesheet proves it, and the proof is
  named.
* **Checked, by capture** — `tools/capture_ui.sh` produced a picture and somebody looked at
  it. **Nothing in this part is in this category**, because the machine this was built on
  has no compositor and no rasteriser (see *What was not reached*, below). A checklist that
  claimed otherwise would be the one thing a review must never be.
* **Not reached** — the reason, and the exact step somebody with a display takes.

Every row below therefore ends with the artefact that answers it. Where the artefact is a
test, the test's name is given, because "tested" is a claim and a name is a check.

## 1. Spacing

| What | The rule | Where it lives | How it is checked |
| --- | --- | --- | --- |
| The grid | Every gap, pad and inset is a multiple of 8 px, with 4 px for the tight pairs | `data/design/ui-tokens.json:grid` | `tests/test_ui_tokens.py::TestGrid`, `tests/test_ui_tokens.py::TestDensity` |
| Row height | Comfortable 56 px, compact 44 px, both from the record | `ui-tokens.json:density` | `tests/test_part_ui_widgets.py` (density rows) |
| Card padding | `grid.card` inside, `grid.gutter` between cards | `grid` block, read by `widgets/surface.py` | `tools/render_ui_css.py --check` |
| The sidebar | `sidebar_width()` from the record, not from a constant | `widgets/window.py` | `tests/test_part_ui_widgets.py` |
| The bar preview | Its height, radius and margin are the bar's, scaled | `widgets/surface.bar_preview_plan` | `tests/test_part_ui_gallery.py::TestTheBarPreview` |

Nothing in the widget layer writes a pixel number: `Surface.token()` and
`design.token()` are the only ways a number arrives, so a hard-coded 12 is a review finding
that a grep for `12` would not find and a grep for `set_size_request(` would. The two
places that *do* call `set_size_request` (the badge and the bar preview) take their numbers
from the record.

## 2. Contrast

The brief asks for 4.5:1 on body text and 3:1 on large text and on the boundary of a
control. The palette is the shell's, so this checklist can only hold the *settings window*
to it:

| Pair | Where | How it is checked |
| --- | --- | --- |
| `on_surface` on `surface` | every card | ``tests/test_part_ui_contrast.py`` — the record's own contrast helper computes the ratio and asserts ≥ 4.5 for body, ≥ 3.0 for a large label |
| `on_surface` on `surface_variant` | a raised row inside a card | the same test, same thresholds |
| `accent_fg` on `accent` | a suggested-action button, a selected tile | the same test at 4.5 |
| `outline` on `surface` | a control's edge (3:1) | the same test at 3.0 |
| `dim-label` on `surface` | a subtitle | **not reached**: `dim-label` is Adwaita's own class and its colour is the theme's, not ours. A session with a high-contrast theme gets Adwaita's answer. See *What was not reached* |

The helper is
`iarch_settings.services.themes.contrast_ratio(colour, background)` and it is used rather
than a printed number, so changing a preset's surface cannot silently drop the body text
below the threshold — the test fails on the preset that changed.

## 3. Focus rings

| What | The rule | Where | How it is checked |
| --- | --- | --- | --- |
| Every control | A visible ring drawn *outside* the control's edge, never by a border-width (which GTK scales with the display) | `glass.css.in`, the `:focus-visible` block, from `ui-tokens.json:shadows.insets.hairline-accent` | `tools/render_ui_css.py --check` (the sheet is rendered from the record) and `tests/test_part_ui_widgets.py::TestTheNumbersAreTheRecords` |
| The ring's offset | 2 px, from `grid.gap` | the same block | the same |
| Rows | A focused row's ring is the accent inset, not the hover lift | the same block | reading `glass.css` |

The reason a ring is an inset shadow rather than `border: 1px` is written into
`ui-tokens.json:shadows._note`: GTK multiplies a border-width by the scale factor, so a
1 px border is 2 px on a HiDPI screen and an inset shadow is one pixel at every scale.

## 4. Keyboard

| Interaction | Keyboard path | How it is checked |
| --- | --- | --- |
| Every page | Reachable from the sidebar tabs: GTK's own tab list is a `Gtk.ListBox`, so arrow keys move and Return selects | `tests/test_part_ui_widgets.py` (the sidebar is a `Gtk.ListBox`, not a box of buttons) |
| Search | <kbd>Ctrl</kbd>+<kbd>F</kbd> focuses it; Down moves into the results; Escape clears | `widgets/search_panel.py`, and the search's own tests in `tests/test_settings_search.py` |
| A tile | A `Gtk.Button`, so Space and Return press it | `widgets/surface.tile_grid` |
| The bar's widget order | Every widget has an up and a down button, and both call `bar_design.move` — the same function the drag gesture calls | `tests/test_bar_designer.py::TestTheReorder` |
| The undo | A button, visible for ten seconds; its row is drawn from `bar_design.last_undo` | `tests/test_bar_designer.py::TestApplyAndUndo` |
| Escape | Closes the window's search first, then the window | `widgets/app.py`, the window's `close-request` |

There is no gesture in this application without a keyboard path: the brief's "drag and drop
*with* an up/down fallback" is the rule, and the way it is kept is that the drag calls
`bar_design.move` rather than reordering a list itself.

## 5. Right to left

| What | The rule | How it is checked |
| --- | --- | --- |
| Margins | `start`/`end`, never `left`/`right`, in every widget | `tests/test_part_ui_widgets.py::TestRightToLeft` (a source scan for `set_margin_left`/`_right`) |
| Alignment | `set_xalign(0.0)` on a label is start-aligned; nothing calls `Gtk.Align.END` for text | reading `widgets/surface.py` |
| Icons | Directional glyphs come from the icon theme's own `-rtl` names, which GTK substitutes | `data/design/adwaita.json` records the names symbolic-only |
| The sidebar's indicator | Placed from measured geometry, so it follows the sidebar wherever the locale puts it | `services/motion.indicator_offset` |
| **Not reached** | An actual RTL session (`LANG=ar`, `GTK_TEXT_DIRECTION_RTL`) has not been run. The steps are in *What was not reached* |

## 6. HiDPI

| What | The rule | How it is checked |
| --- | --- | --- |
| Edges | A hairline is an inset shadow with `spread: 1`, never a border-width | `ui-tokens.json:shadows.insets` and its `_note` |
| Icons | Symbolic SVGs, which GTK re-renders at the scale factor; `-gtk-icon-size` is set in CSS rather than in pixels in Python | `glass.css` (`iarch-nav-icon`) |
| The bar preview | Drawn at its own pixel width, so a 2× screen gets a 2× preview rather than a blurry one | `surface.bar_preview_plan` |
| Type | The type scale is in `pt`, which GTK scales; nothing sets a pixel font size | `ui-tokens.json:type` |
| **Not reached** | A session at 200 % has not been run. The steps are in *What was not reached* |

## What was not reached, and exactly how to reach it

The build machine has no compositor, no display and no working SVG rasteriser
(`cairosvg` cannot load libcairo here). Every claim in `docs/UNVERIFIED.md` about a rendered
window is therefore still open; the ones this part adds are UI-09 to UI-16. To close them:

```
# 1. A session with this project's own shell
git clone https://github.com/nawab-safari/iarch-by-safari && cd iarch-by-safari
./install.sh                     # or: docs/INSTALL.md, step by step
# log out and back in, choosing the iarch session

# 2. The window, on one page
printf '{"app": {"last_page": "home"}}\n' > "$HOME/.config/iarch/settings.json"
PYTHONPATH=iarch/settings-app:. python3 -m iarch_settings

# 3. A picture of every page, with the script that tries four strategies
tools/capture_ui.sh
tools/capture_ui.sh --page gallery     # every widget in every state

# 4. The three checks that need a person, on the gallery page
#    - spacing: does every card's padding match its neighbour's?
#    - contrast: read the subtitle on the darkest card; it must be readable at arm's length
#    - focus: Tab through the page; the ring must be visible on every control, including
#      the tiles and the sidebar rows.

# 5. RTL and HiDPI
LANG=ar_SA.UTF-8 GTK_TEXT_DIRECTION_RTL python3 -m iarch_settings
GDK_SCALE=2 python3 -m iarch_settings
GDK_DPI_SCALE=1.5 python3 -m iarch_settings

# 6. Reduced motion
#    set "Reduce motion" on the Animations page, then change pages: nothing may slide,
#    fade or spring, and the sidebar indicator must jump rather than slide.
```

The four strategies `tools/capture_ui.sh` tries, in order, are an existing session, a nested
compositor (`Hyprland --headless` or `weston --backend=headless`), Xvfb, and the printed
manual steps above. It exits 0 on the fourth because "there is no display here" is an
answer, and because a CI job that fails for having no compositor would train people to
ignore the job.

## The checklist as a list somebody can work through

- [ ] Open every page; each has a header with an icon badge, a title and a subtitle.
- [ ] Change pages; the transition is a slide and a fade, about 200 ms, and it does not
      stutter on the gallery page (the heaviest one).
- [ ] Watch the sidebar indicator; it slides between rows instead of blinking.
- [ ] Turn on Reduce motion; repeat the two steps above; nothing animates.
- [ ] Tab through the Home page; the ring is visible on the hero's tile, the strip's pills
      and the sidebar rows.
- [ ] Press the search field's results with the keyboard only.
- [ ] Switch to compact density; every row shrinks and nothing overlaps.
- [ ] Switch to the light preset; no text disappears into a card.
- [ ] Open the Bar Designer; the preview's shape matches the bar; press a preset, then
      Undo within ten seconds, and the bar is where it was.
- [ ] Drag a widget in the designer; then do the same with its up button; the two agree.
- [ ] Open the Gallery page; all eight states are legible and distinguishable.
- [ ] Set `GDK_SCALE=2`; no hairline becomes two pixels and no icon is blurry.
- [ ] Set `GTK_TEXT_DIRECTION_RTL`; the sidebar is on the right and nothing is clipped.
- [ ] Run `tools/capture_ui.sh`; it either writes the pictures or prints the exact steps.
