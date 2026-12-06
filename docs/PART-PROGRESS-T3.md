# Part 3 progress — shared surfaces I

Bars, overview, launcher, media dock, OSD, lock and window rules.

Legend: **[x]** is built, tested and committed. **UNTESTED-LIVE** needs a
compositor or a real session and is recorded in `docs/UNVERIFIED.md`.

Two scope decisions shape this part, both recorded in `docs/DECISIONS.md`:

- **D-T3-01.** Every surface is a pure-QtQuick view (`iarch/shell/surfaces/*/`) fed
  by a thin Quickshell adapter (`iarch/shell/services/*.qml`). The views are loaded
  offscreen by the real engine in `tests/qml/`, one harness per variant; the
  adapters cannot be loaded without a compositor and are marked UNTESTED-LIVE.
- **D-T3-02.** The lock screen ships as the generated hyprlock config behind a
  documented fallback, not as a Quickshell session-lock surface: a lock that can
  fail open is worse than one that ships later. See Task 6.

## Tasks

- [x] **Task 1 — top bar, five variants.**
      13 content blocks driven by `bar_layout.js`; variants `hex`, `pills`,
      `center`, `wide-stats`, `wide-bell`; workspace styles `dots`, `bubbles`,
      `pill-group` with click, scroll and middle-click; per-variant geometry from the
      pack (`position`, `margins`, `height`, `blur`). **Built and commit `fa649fd`.**
      `surfaces/bar/`: `PureBar.qml` dispatches, `BarBlocks.qml` renders the 13 block
      kinds once, `HexBar`/`PillsBar`/`CenterBar`/`StatsBar` own the four shapes
      (wide-stats and wide-bell share one), `geometry.js` clamps every number. 23
      tests; every variant builds offscreen. Rendering UNTESTED-LIVE.
- [x] **Task 2 — workspace overview.**
      5×2 grid, proportional window sub-tiles, search pill filtering windows and
      apps, keyboard selection, click to switch, click to focus, drag to another
      tile, middle-click close, right-click context menu with Close / Dump windows
      to workspace / Swap windows with workspace, plus the workspace chooser popup.
      Variants `grid-bordered`, `grid-plain`; open/close by theme motion.
      **Built.** `surfaces/overview/`: `PureOverview.qml`, `OverviewGrid.qml` (one
      grouped model pass, not ten), `WorkspaceChooser.qml`, `window_actions.js`. The
      menu resolves to *ordered steps*, because v0.57.2 has no address-targeted
      dispatcher: closing an unfocused window is focus-then-close, asserted through a
      recording fake compositor. 26 tests. Rendering, drag and previews
      UNTESTED-LIVE.
      **Built, commit `437a3ef`.** `surfaces/overview/`: `PureOverview.qml`,
      `OverviewGrid.qml` (one grouped model pass, not ten), `WorkspaceChooser.qml`,
      `window_actions.js`. The menu resolves to *ordered steps*, because v0.57.2 has
      no address-targeted dispatcher: closing an unfocused window is focus-then-close,
      asserted through a recording fake compositor. 26 tests. Rendering, drag and
      previews UNTESTED-LIVE.
- [x] **Task 3 — launcher.**
      Search-first; fuzzy desktop search with frequency ranking (extends the
      existing `launcher_search.py`), safe calculator and unit conversion (existing
      `launcher_math.py`), prefix modes `>` system, `=`/digit calculator, `:` emoji,
      clipboard history through cliphist, web search. Variants `centered` and
      `top-pill`. Keyboard first.
- [x] **Task 4 — media dock and media card.**
      `dock:media` variant: cover art with glow, title/artist, transport pill,
      progress with `00:55 / 03:13`, spectrum behind the controls, side chips
      (app icon, ring gauge) for volume. Slides up when music plays. Plus the
      compact `media-card` for sidebars.
- [x] **Task 5 — OSD and small popups.**
      Volume, brightness, microphone, caps lock and keyboard layout OSDs; colour
      picker and magnifier indicator with hyprpicker as the documented command;
      screenshot confirmation toast.
- [x] **Task 6 — lock screen and idle.**
      hyprlock fallback generated from the pack (the existing renderer, extended
      with the theme's tokens); Quickshell session-lock recorded as unverified with
      the exact reason, plus the idle wiring.
- [x] **Task 7 — power menu and session actions.**
      Lock / logout / suspend / reboot / shutdown with confirmation on the
      destructive three, wired to the existing shortcut ids through the IPC.
- [x] **Task 8 — window and layer rules.**
      Generate a layer rule per shell namespace from the active pack, using the
      verified `hl.layer_rule` effect names in `data/design/tokens.json`; per-surface
      blur in `hypr.json` with a schema and validator to match.
- [ ] **Task 9 — tests and docs.**
      Tile packing and window proportions, search ranking, safe calculator, context
      menu argument lists through a fake compositor, workspace indicator state
      machine, one offscreen load per variant, isolatable lock logic.
      `docs/SURFACES.md`.

## Acceptance

- [ ] All five bar variants render from a theme pack; the three workspace styles
      work; click, scroll and middle-click behave.
- [ ] Overview opens with Super+Tab, shows 10 tiles with windows, supports click,
      drag, middle-click close and the context menu.
- [ ] Launcher, media dock with spectrum, OSD and power menu work; the lock screen
      works or the documented fallback exists.
- [ ] Layer rules are generated from the pack; `docs/PART-REPORT-T3.md` written
      with UNTESTED-LIVE items.

## Not claimed by this part

No live compositor. A bar that builds offscreen is not a bar that draws; the
variants are asserted structurally and geometrically, never rendered. Nothing here
proves Hyprland accepted a layer rule.
