# surfaces/bar — the top bar, five variants

## Purpose

One bar, five looks. The active pack names a variant in `layout.json`
(`surfaces.bar.variant`); this folder turns that name into a shape and renders the
blocks the pack asks for, in the order it asks for them.

| Variant | Shape |
| --- | --- |
| `hex` | Full-width dark bar with angled ends and angled separators; round search button in the middle, gauges at the right |
| `pills` | Three separate floating pills: media, workspaces, clock and status |
| `center` | A compact bar centred at the top, plus a corner cluster for Wi-Fi and Bluetooth |
| `wide-stats` | Full-width translucent bar, window title pinned left, gauges and capture in the middle |
| `wide-bell` | As `wide-stats` plus the notification bell with its count |

## Inputs

`PureBar.qml` takes `variant`, `blocks` (already filtered by
`services/bar_layout.js`, so an unknown name never reaches a component lookup),
`services` (a bag of read-only adapters) and `translucent`. Geometry comes from
`geometry.js`: `barWidth`, `barHeight`, `barOrigin`, `groups`, `chamfer`. Every
function clamps, so a pack with an absurd margin produces a bar on screen rather
than a bar of negative width.

## Outputs

`activated(name)` for every block a person clicks, and `workspaceRequested` /
`specialRequested` from the indicator. Nothing here calls a service: the adapter
(`services/BarWindow.qml`) owns every side effect.

## Verification

- Builds offscreen in a real engine: `tests/qml/BarVariantsHarness.qml`, run by
  `tests/test_shell_bar_surface.py`, which also asserts that a variant that builds
  but renders nothing is a failure.
- Arithmetic: the same test file calls `geometry.js` through Node.
- `pyside6-qmllint` clean with `required`, `unused-imports` and `unqualified` on.
- **UNTESTED-LIVE.** No compositor, so no layer-shell surface, no blur and no frame
  was ever drawn. The bar's position on a real screen is the adapter's claim, not
  this folder's.
