# Part UI — premium interface update: progress

The brief for this part is strictly cosmetic: look, feel, icons, customisation and
motion. Nothing here touches the installer, the package lists, the browsers or the
applications this project installs. Every task below keeps the record-driven
architecture the rest of the repository is built on — a value the code draws comes
from a record, and a renderer refuses a name the record does not carry.

Each box is ticked only after the work is built, tested and committed. If this file
says a box is empty, that task has not been started.

- [x] **Task 1 — Visual language.** `docs/UI-DIRECTION.md` states the visual language
      (layered glass, soft shadows, the 8 px grid, radius tiers, type scale, accent
      gradients, icon badges, density modes) and `data/design/ui-tokens.json` carries
      every number it states, with a schema. Every later task draws from those tokens.
- [x] **Task 2 — Own icon system.** An open-licensed SVG set vendored as
      `iarch-<name>-symbolic.svg`, licence verified and recorded in
      `THIRD_PARTY_NOTICES.md`, registered through a `Gtk.IconTheme` search path with a
      fallback chain; every sidebar item, page header, row and button carries an icon;
      category rows get gradient rounded-square badges; the placeholder icons are
      replaced; tests assert every icon name in every record exists.
- [x] **Task 3 — Settings app redesign.** Floating glass sidebar with grouped sections
      and an animated active indicator, search with live results, large page headers,
      section cards, rows with an icon badge, title, subtitle and control; restyled
      switches, sliders with a value bubble, dropdowns, segmented controls, a colour
      swatch picker and key capture; empty and error states, toasts, a 200 ms
      slide-and-fade page transition, hover and press feedback, comfortable and compact
      density, dark and light, a reduced-motion fallback, and a new Home page with a
      hero theme preview, quick-action tiles and a system status strip.
- [x] **Task 4 — About page.** Logo, name, version, build and commit; a Developer card
      naming "Nawab Safari" of "Nawab Safari Development" with icon buttons for the
      portfolio, the GitHub profile, this repository, issues, releases and email; Open
      and Copy on every link; `data/contacts.default.json` at schema v3 so the page is
      never empty; strict `https`/`mailto` validation with tests; the open-source licence
      sub-page kept; Contact becomes an alias of About.
- [x] **Task 5 — Bar and navbar customisation.** The Noctalia classic engine driven by
      every supported key with the Island, Notch-centre, Split-pills, Dock-bottom and
      Minimal presets; the Quickshell dynamic engine with the liquid workspace pill,
      magnifying app strip, window title, hover-expanding media mini-player, tray
      popover, CPU/RAM/network/battery pills that expand to mini charts, a notification
      bell with a badge, a clock that expands to a calendar, glass blur, edge glow,
      auto-hide and per-monitor placement; and a Bar Designer page with a live preview,
      preset choice, drag-and-drop widget reorder with an up/down fallback, per-widget
      edit, position/height/radius/margin/transparency/blur/shadow/accent controls, all
      in a schema-checked record, applied with a 10 s Undo and rolled back on error.
- [x] **Task 6 — Theme Studio polish.** Preset gallery thumbnails, accent picker, radius,
      blur, transparency, density, fonts, icon pack, cursor, animation personality,
      export/import and a live preview.
- [x] **Task 7 — Motion.** The sidebar indicator, page transitions, toggle springs,
      number roll-ups and hover lift, all respecting reduce-motion, with a performance
      and quality guard.
- [x] **Task 8 — Quality.** Tests for icon coverage, row kinds, the About links and
      validators, the bar designer records and reorder logic; `tools/capture_ui.sh`;
      a UI gallery page showing every widget in every state (the sixteenth page is
      `designer`, the seventeenth is `gallery`); `docs/UI-REVIEW.md`; and every
      repository gate green.
- [ ] **Report.** `docs/PART-REPORT-UI.md` marks every task Done, Partial or
      UNTESTED-LIVE and carries the exact capture steps.

## Running gates

```
PATH=/tmp/venv2/bin:$PATH /tmp/venv2/bin/python -m unittest discover -s tests -p 'test_*.py'
```
