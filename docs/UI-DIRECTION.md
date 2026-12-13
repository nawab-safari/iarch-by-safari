<!-- Copyright (C) 2026 Safari — GPL-3.0-or-later -->

# The interface direction

This is the visual language of the settings window and the shell's bar: what the surface
stack is, how far apart things sit, how loud a heading is allowed to be, how a badge is
built, how a mode switch changes the rhythm, and what motion is for. Every number it names
lives in `data/design/ui-tokens.json`; every number *that* record shares with the session
lives in `data/design/tokens.json`, and the shared ones are joins rather than copies.

The rest of the document is the reasoning, because a value with a reason is what stops the
next person from picking a different one.

## The two records, and why there are two

`data/design/tokens.json` is the **session's** record: compositor gaps, window rounding,
intensity alphas, the font stack, the motion curve the shell animates on. It is written for
an environment where a window is a hole in a blurred background.

`data/design/ui-tokens.json` is the **interface's** record: how many elevation levels a
card may have, which shadow stands for which lift, how tall a row is in each density mode,
how far a page slides in, what a badge looks like. It is written for a window that has to
be legible on top of a desktop it does not control.

They are two records because they answer to different things. The first answers to the
compositor — change `spacing.sm` and the gaps *between windows* change. The second answers
to the interface — change `density.comfortable.row_min_height` and the rows *inside a
window* change. What they may not do is disagree about a measurement both of them use, so
`ui-tokens.json` names a `tokens.json` role wherever one exists:

| ui-tokens block | join | meaning |
| :--- | :--- | :--- |
| `grid` | `spacing` | the 8 px rhythm is `tokens.json:spacing`, and `steps` is the closed list of gaps a layout may use |
| `radius.tiers` | `radius` | a badge is `sm`, a card is `md`, a hero is `lg` — roles, not numbers |
| `type.scale` | `font.sizes` / `font.weights` | a title is `xl` at `semibold`, never "20 px bold" |
| `motion.durations` | `motion` | a hover is `fast`, and a page transition is the one duration stated as a number (200 ms) because it is the interaction's contract |
| `gradients` | `accent` | every gradient resolves `accent.primary` → `accent.secondary` |

`tests/test_ui_tokens.py` resolves every join and refuses a mismatch. A record that names a
role cannot hold a stale copy of the role's number; that is the whole reason for the join.

## Surfaces: six levels, no seventh

The window is a stack, and each level is allowed to be one thing:

| level | what it is | depth |
| :--- | :--- | :--- |
| `canvas` | the window behind everything | no border, no shadow |
| `sidebar` | the floating navigation card | `hairline` ring, `e1` |
| `card` | a section of rows | `hairline` ring, `e1` (→ `e2` on hover) |
| `hero` | the Home hero, the bar preview | no ring, `e2` |
| `popover` | dropdowns, toasts, the value bubble | `hairline` ring, `e3` |
| `inset` | a well inside a card | none |

Two rules make the stack read:

1. **A surface is a tint over a colour libadwaita owns, plus an alpha.** `card` is
   `@card_bg_color` at 0.62, not a hex value. That is why the same card reads correctly in
   dark, in light and at every accent preset: the base colour moves, the interface's alpha
   over it does not.
2. **An edge is a 1 px inset ring, never a border-width.** GTK scales `border-width` with
   the display's scale factor, so a 1 px border is two pixels on a HiDPI screen. An inset
   box-shadow with a 1 px spread and no offset stays one pixel at every scale, and it is
   the same trick the session's own sheets use.

The floating sidebar is the one structural change: it is a card inset from the window edge
by `grid.base`, so the window reads as two panes of glass on the desktop rather than as one
painted rectangle. That inset is the visual statement of "this is a composited desktop",
and it is why the sidebar carries `e1` and the canvas carries nothing.

## Depth: three elevations

```
e1   offset-y 1   blur 2    spread  0   alpha 0.18    a card at rest
e2   offset-y 4   blur 12   spread -2   alpha 0.22    a card that is the focus, or hovered
e3   offset-y 10  blur 28   spread -6   alpha 0.26    a popover, a toast
```

Three, because depth is a signal and a fourth level is a fourth thing to learn. `e1` says
"this is a surface"; `e2` says "this surface is the one you are working on"; `e3` says "this
is above the window". Nothing else is allowed to cast a shadow, and no blur above 28 is
allowed at all: a larger blur stops reading as depth on a translucent card and starts
reading as a smudge. The `hairline` inset is not an elevation — it is how an edge is drawn.

## The grid

Everything horizontal and vertical is a multiple of 4, and the default rhythm is 8. The
allowed gaps are `grid.steps` — `4, 8, 12, 16, 24, 32, 48, 64` — and a stylesheet padding or
margin outside that list fails the build. Eight rather than ten because the type scale is
built on 11/12/14/16/20/28 and the icon sizes are 16/20/28/32: an 8 px grid is the one
rhythm on which both of those land on integers at every density mode.

Where a gap means something, it has a role rather than a size:

| gap | step | what it separates |
| :--- | :--- | :--- |
| inside a badge | 4 | the icon from its badge edge |
| between a badge and its text | 12 | the icon column from the label column |
| between rows | 4 | two rows of the same card |
| inside a card | 16 | the card's content from its edge |
| between cards | 16 | two sections on a page |
| page margin | 24 | the page's content from the window edge |

## Radius tiers

A radius is a role in `tokens.json:radius`, never a number: `badge`/`control` → `sm`,
`card`/`window` → `md`, `hero` → `lg`, `pill` → `pill` (999, clamped by the renderer). One
consequence worth stating: a badge is *not* a circle. A rounded square at `sm` reads as a
badge with a shape of its own; a circle reads as an avatar, and the interface already uses
one of those for the person on the About page.

## Type scale

Seven roles, because a window needs seven and no more:

| role | size | weight | where it is |
| :--- | :--- | :--- | :--- |
| `display` | `xxl` (28) | bold | the Home hero's title, and nothing else |
| `title` | `xl` (20) | semibold | a page header's title |
| `heading` | `lg` (16) | semibold | a card's title, a group's header |
| `body` | `md` (14) | regular | a row's title |
| `subtitle` | `sm` (12) | regular | a row's second line |
| `caption` | `xs` (11) | medium, +0.2 tracking | a status-strip label, a badge's count, a slider's value |
| `mono` | `sm` (12) | regular | a commit hash, a path, a command |

Two tracking values only: `-0.4` at `display` and `-0.2` at `title`, because optical
tracking is what makes large type sit tight; every other role is at `0`. The scale is a
hierarchy, not a slider: a page has one `title`, its cards have `heading`s, and a `display`
appears once, on Home.

## Accent gradients

Four gradients, all resolving `accent.primary` → `accent.secondary` at 135°, the angle the
session's window border already uses:

| gradient | alphas | where |
| :--- | :--- | :--- |
| `accent` | 0.90 → 0.70 | an icon badge's tint, the suggested-action button |
| `hero` | 0.22 → 0.06 | the Home hero's wash behind its preview |
| `selected` | 0.16 → 0.04 | the selected sidebar item, the checked quick-action tile |
| `edge` | 0.55 → 0.10 | the 1 px rim of a hero card |

The angle matching the compositor's border angle is deliberate: the window's frame and the
card inside it lean the same way, so a translucent window looks lit from one direction
instead of two.

## Icon badges

A row's icon sits in a 32 px rounded square (`badge`, radius `sm`) with an 18 px glyph in
white at 0.96 alpha, on a two-stop gradient picked by category:

| tint | from → to | category |
| :--- | :--- | :--- |
| `neutral` | `#8b95ff` → `#5eead4` | ordinary rows: the accent, so it follows the person's choice |
| `system` | `#5eead4` → `#2bb3a3` | what the machine reports |
| `warm` | `#fbbf24` → `#e08c1a` | appearance, warmth, brightness |
| `cool` | `#60a5fa` → `#3b6fd4` | network, connectivity, remote things |
| `danger` | `#f87171` → `#d14545` | destructive rows |
| `success` | `#4ade80` → `#22a35a` | a satisfied check |

`neutral` is not a fixed colour: it *is* the accent, so the common row follows the person's
choice while the semantic rows keep their meaning at every preset. An icon fills 18 of its
32 px box: an icon that fills its badge stops reading as a badge and starts reading as a
coloured blob, which is what the old two-tone placeholder icon looked like.

## Density modes

Two, and they compress the same rhythm rather than inventing a second one:

| | comfortable | compact |
| :--- | :--- | :--- |
| row height | 48 | 36 |
| row padding | 8 × 16 | 4 × 12 |
| row gap | 4 | 4 |
| card padding | 16 | 12 |
| card gap | 16 | 12 |
| sidebar row height | 40 | 32 |
| sidebar width | 248 | 224 |
| badge | 32 | 28 |
| body size | `md` | `sm` |

Compact is smaller at **every** key — that is a test, not a promise. A third mode is refused
until somebody can name a screen it is for: three densities is a preference survey, two is a
choice.

Both modes are dark and light agnostic: the density changes measurements, never colours,
because a compact light mode is still a light mode.

## Motion

Motion explains a change; it does not decorate one.

| what moves | duration | easing |
| :--- | :--- | :--- |
| hover and press | `fast` (120 ms) | standard |
| a switch, an expander | `normal` (220 ms) | standard |
| a page change | 200 ms | `emphasized` |
| the sidebar indicator | `normal` | `emphasized` |
| a number rolling up | `slow` (380 ms) | `decelerate` |
| a toast | `normal` | `enter` on the way in, `exit` on the way out |

A page change is a 200 ms slide of `grid.base / 2` (4 px) plus a fade: enough that the eye
follows which pane moved, short enough that a person tabbing through six pages does not
wait. The one number stated as milliseconds rather than a token is this one, because the
interaction's contract should not get slower because somebody raised the session's animation
speed.

**Reduce motion means no motion.** When the person asks for it, every duration above
becomes 0, the stagger becomes 0, and the only property still allowed to transition is
opacity — and at 0 ms, so nothing fades either. GTK cannot express `prefers-reduced-motion`
before 4.20 (`adwaita.json:rejected`), so the window adds `iarch-reduce-motion` from
`animation.reduce_motion` and from `Gtk.Settings:gtk-enable-animations`; the stylesheet
answers that class, not a media query.

**The performance guard.** A transition on `min-width`, `min-height`, `padding` or `margin`
forces a relayout of every row in the card on every frame, and a transition on `box-shadow`
repaints the card's whole area. The sheets transition `background-color`, `color`,
`border-color`, `opacity` and `transform` only; `tests/test_ui_tokens.py` checks that list
against the properties the sheets actually use, so a "smooth" row that would drop a frame on
a laptop is a build failure rather than a complaint.

## Contrast

The interface is checked at WCAG 2.2 AA: 4.5:1 for body text, 3:1 for large text, 3:1 for a
control's own edge and for the focus ring. `ui-tokens.json:colour_pairs` lists every
foreground/background pair the interface draws and the threshold each one owes; the pairs
name libadwaita's colours, so the check runs on whatever preset the session has. The focus
ring is drawn with `outline` (`outline-width`, `outline-offset`, `outline-color`) rather
than a shadow, because an outline is not clipped by an ancestor's overflow — which is
exactly what a scrolling page is.

## RTL, HiDPI, and the keyboard

- **Direction.** Nothing in the layout is left/right; a margin is `start`/`end`. A badge sits
  at the logical start of its row, and the sidebar indicator is drawn on the logical start
  edge. `tests/test_ui_review.py` greps the sheets for a physical `left`/`right` and refuses
  one.
- **HiDPI.** No border-width, no icon size below 16, and every shadow is measured in
  device-independent pixels that GTK scales once. The hairline ring is an inset so it stays
  1 px.
- **Keyboard.** Every interactive surface is reachable by Tab, the focus ring is the outline
  above, `:focus-visible` is the only selector that draws it, and a drag has a keyboard
  equivalent (the bar designer's up/down buttons exist for exactly this reason).

## What is not in this document

The installer's screens, the greeter, the lock screen and the shell's own surfaces. Part UI
is cosmetic and scoped to the settings window and the bar; the sessions's other surfaces
keep the design system `docs/DESIGN-SYSTEM.md` describes. Where the two touch — the bar's
blur, the compositor's rounding — the join in `ui-tokens.json:bar` names the session token
rather than choosing a second value.

## Where to check this

| claim | the check |
| :--- | :--- |
| every join resolves | `tests/test_ui_tokens.py::TestJoins` |
| the grid is the only rhythm | `tests/test_ui_tokens.py::TestGrid` |
| compact is denser than comfortable | `tests/test_ui_tokens.py::TestDensity` |
| the sheets use only recorded properties, classes, colours and pseudo-classes | `tests/test_settings_surface.py` |
| no physical `left`/`right` in a sheet | `tests/test_ui_review.py` |
| every icon a record names exists | `tests/test_icons.py` |
| the whole thing looks right on a real display | `docs/UI-REVIEW.md` — the human checklist, and `docs/UNVERIFIED.md` UI-10 onwards |
