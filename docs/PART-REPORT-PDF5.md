# Part 5 report — the six Dynamic themes

Six packs, six procedural wallpapers, six parity checklists. All six validate, all six
render the same set of files through the same apply pipeline, and **none of them has been
looked at on a screen** — there is no compositor here and the reference screenshots the PDF
prints were never attached. `data/design/themes.json` records every one of them as
`partial` for that single reason, and every Result cell in every checklist says
`not yet compared`. This report is where that is written down rather than implied.

**3,268 tests, OK, 213 skipped.** Part 5 added 34 of them; the three follow-on pieces this
report also covers — the synthesized sounds, the left sidebar's optional panels, and the
self-check — added another 69. The skips are the documented environment ones: 135 need a QML
engine (no `libGL.so.1` in this sandbox), the rest need Jinja2, `dbus-next`,
`luaparser`/`luac` or `shellcheck`, none of which are installed here.

## What landed after the packs

| Piece | Files | Tests |
| --- | --- | --- |
| Per-theme sounds | `iarch/cli/gen_sounds.py` → `data/themes/*/sounds/*.wav` (18 files, 11–57 KB), all six `sounds.json` enabled at 0.32 | 7 in `test_dynamic_packs.py` |
| Left sidebar panels | `surfaces/sidebar/{left_panels.js,PureLeftPanel.qml}`, `services/LeftPanel.qml`, `iarch/cli/shell_local_panels.py`, `data/quotes.example.txt` | 44 in `test_shell_left_panels.py` |
| Self-check | `tools/iarch_check.py`, `scripts/iarch-check.sh`, `install.sh` step 29 | 18 in `test_iarch_check.py` |

**The sounds are synthesised, not sampled.** One entry per theme in `gen_sounds.py`
(a fundamental, a waveform, a decay, a brightness) and one shape per event (a two-note
notification a fifth apart, a 0.12 s volume tick, a 0.50 s switch sweep); 48 kHz, 16-bit,
mono, peak 0.62 so nothing clips when two sounds overlap. Output is byte-stable, so
`--check` compares exactly — unlike the wallpapers, which needed encode headroom.

**The assistant only ever talks to this machine.** `shell_local_panels.py ask` refuses any
host that is not `127.0.0.1`, `localhost` or `::1` before it opens a socket, and a dry run
prints the endpoint and the byte count without the prompt, because a dry run is what gets
pasted into an issue. Its tests stand up a loopback HTTP server and check the answer, an HTTP
error, a non-JSON body, a missing `response` field and a provider that is not running.

**The self-check says `warn`, not `fail`, for anything the session can live without.** A
missing `grim` is a warning with the command that installs it; a pack whose `motion.json` is
gone is a failure, because that pack cannot apply. `install.sh` runs it as step 29 and prints
the one command to re-run afterwards.

---

## Task by task

| Task | State | Evidence |
| --- | --- | --- |
| 1. Six packs written, previewed, validated | **Done** | `data/themes/{ember,gold-noir,violet-dusk,forest-mist,mauve-eclipse,crimson-flow}/`, 7 documents + 1 recipe each; `iarch-theme validate` passes on all six; `iarch-theme preview` draws a deterministic PNG for each |
| 2. `iarch/cli/gen_wallpapers.py` renders one wallpaper per theme | **Done** | `assets/wallpapers/themes/*.webp`, 3840×2160 WebP, 558–578 KB, mean luminance 0.058–0.121; `--check` verifies all six |
| 3. Contrast, variant-existence and surface-registration tests | **Done** | `tests/test_dynamic_packs.py` — 34 tests |
| 4. Pack-level `apply` on a temp HOME for all six | **Done** (renderer) | every pack produces the same 13 outputs; the transaction itself is `ENG-25`, unchanged |
| 5. Honest statuses in `data/design/themes.json` | **Done** | all six `partial`, with the PDF named as the source; `docs/themes/STATUS.md` regenerated |
| Parity checklists, 25 items each | **Done** | `docs/themes/<id>.md`, generated, Result column empty by design |

## What each pack actually says

| Theme | Bar | Overview | Right sidebar | Left sidebar | Fill |
| --- | --- | --- | --- | --- | --- |
| Ember | `hex` | `grid-bordered` | `tiles` | `media` | solid, chamfer 10 |
| Gold Noir | `pills` | `grid-plain` | `tiles` | `media` | glass |
| Violet Dusk | `center` | `grid-plain` | `tiles` | `day` | glass |
| Forest Mist | `wide-stats` | `grid-plain` | `circles` | `day` | solid |
| Mauve Eclipse | `wide-bell` | `grid-plain` | `circles` | `assistant` | glass |
| Crimson Flow | `wide-bell` | `grid-plain` | `tab-strip` | `day` | solid |

Four of the five bar variants and both overview variants appear, which is what the PDF
asks: six themes that are six looks, not one look six times. The accents are six distinct
colours and a test asserts that.

## The decisions this part made

**One table, six packs.** `iarch/cli/dynamic_packs.py` holds the six `SPECS` entries and
builds all seven documents and the checklist from each. Hand-writing 42 JSON files would
have produced six slightly different contracts — one palette with nine roles, one missing a
wallpaper, one whose `variants` list disagreed with its `layout.json` — and each of those is
a validator failure discovered after the commit. `--check` re-derives every file, so a hand
edit to one pack file fails a gate.

**The palette grew from eight roles to fourteen, additively.** The PDF asks each theme to
define `surface-high`, `text-muted`, `accent-2`, `success`, `warning` and `urgent`, and the
format had eight. The schema now requires all fourteen and the shell's own QML projection
still carries eight, because the projection's shape is validated exactly by
`projection.js` and adding a key there would refuse every theme. The extra six reach the
compositor borders, the terminal, the GTK/Kvantum app styling and the wallpaper recipes.
A test asserts the extra six never leak into the projection.

**`outline` was raised in all six palettes, and in the reference pack.** The first render of
the contrast test failed: every theme's hairline sat at 1.5–2.9:1 against its own surfaces,
below the 3:1 WCAG 1.4.11 floor for a boundary a person has to be able to find. The
expectation was right and the colours were wrong. `outline` now clears 3.1:1 on all three
surfaces (it clears 4.5:1 on background) in every pack, and the format example
`dynamic-reference` was corrected with them rather than left as the one pack that fails the
rule it documents.

**`text-muted` is gated at 4.5:1 on two surfaces and 3:1 on the third.** It is a dimmed
label by design; holding it to full text contrast on the raised surface would mean it is no
longer muted. The test states which surface gets which floor instead of quietly exempting
it.

**`apply` reaches the transaction, and the old test was updated to say so.** One test
asserted `no installed dynamic pack: ember`, because ember was a status row and nothing
else. Part 5 wrote the pack, so the id now resolves and the refusal moved one step later —
`dynamic_engine_enabled is false; explicit opt-in is required`. That is not a weakening:
the property both versions assert is *no silent fall back to the Classic renderer, and no
file written*. The test now asserts the refusal, the message, and that the temp config tree
is still empty.

**Wallpapers are recipes in the pack and art in `assets/`.** A recipe names palette
**roles**, never colour values, so a wallpaper cannot drift out of its palette. The art
lives beside the other generated wallpapers, not inside `data/` where the schema-pair gate's
"every JSON has a schema" rule would have to special-case a binary-adjacent directory.
`gen_wallpapers.py` renders it through the same seeded, budgeted pipeline the six glass
presets use; there is no second art pipeline.

**A 20 KB headroom was added to the encoder.** The first render landed `ember` at 610 KB and
the check refused it at 596 KB on the next run — WebP output depends on the Pillow and
libwebp versions, so a file written exactly at a 600 KB ceiling on one machine is over it on
another. `ENCODE_HEADROOM` holds back about three percent, less than one quality step.

## Gate results

| Gate | Result |
| --- | --- |
| `python3 iarch/cli/dynamic_packs.py --check` | all 54 files match a fresh render |
| `python3 iarch/cli/gen_wallpapers.py --check` | 6 theme + 6 desktop + 4 generated presets: 4K, inside 600 KB, dark |
| `python3 iarch/cli/gen_theme_status.py --check` | current |
| `iarch-theme validate` × 7 (six packs + reference) | all valid |
| `python3 iarch/cli/gen_sounds.py --check` | all 18 sounds match a fresh render |
| `./scripts/iarch-check.sh --quiet` | on this checkout: 31 ok, 15 warnings (every session command absent from this sandbox), 0 failures |
| Full suite | **3,268 tests, OK, 213 skipped** |
| CI workflow | `dynamic_packs.py --check` and `gen_sounds.py --check` added beside the other generators |

## UNTESTED-LIVE

Recorded as THEM-01 … THEM-07 in `docs/UNVERIFIED.md`:

1. **Screenshot parity** — no screenshots were supplied and no session exists. This is the
   one item that keeps all six at `partial`.
2. Whether Hyprland or another background service draws the rendered wallpaper.
3. Whether a live compositor accepts the generated `theme.lua` include (layers, blur,
   borders, animation preset).
4. Whether the bar and overview variants look like their names at 100 % and 200 % scale.
5. The left sidebar's `media` / `assistant` panels — now drawn and tested through Node, but
   never on a screen, with no folder scanned by the shell and no local model answering
   (`THEM-05`, `PANEL-01`, `PANEL-02`).
6. Per-theme sounds — 18 WAVs, in format and enabled, never played on a speaker (`THEM-06`).
7. Font resolution on a real machine (`THEM-07`).

## Risks

- **A theme marked `partial` is offered for application.** That is deliberate — the pack
  validates and renders — but it means somebody can select a theme whose look has never been
  reviewed on a screen. The Settings label carries the word `partial`; if that is not enough,
  the status should gate application instead.
- **The left sidebar variants now open a panel nobody has looked at.** `media` and
  `assistant` draw the panel `left_panels.js` decides, from data the adapter reads; a pack
  selecting Mauve Eclipse gets an assistant that says `Not configured` until a local model is
  running. The layout and the words are tested; the picture is not.
- **`surfaceStyle: glass` needs a compositor that blurs.** Ember, Forest Mist and Crimson
  Flow are solid for that reason; the other three are translucent and look like flat panels
  without blur.

## Suggested commit message

```
feat: the six Dynamic themes, built from one table

data/themes/{ember,gold-noir,violet-dusk,forest-mist,mauve-eclipse,crimson-flow}/
are directory packs of seven documents plus one wallpaper recipe each, generated
by iarch/cli/dynamic_packs.py from the PDF's Part 5 descriptions. All six
validate, render previews, produce the same apply outputs, and carry a 25-item
parity checklist in docs/themes/<id>.md with an empty Result column.

Nothing here has been looked at on a screen, so data/design/themes.json records
all six as `partial` rather than `shipped`; that is what the status enum gained
the word for.

Two format changes, both additive: the palette carries fourteen roles instead of
eight (the shell's own projection still carries eight, so a QML reader is
unaffected), and a wallpaper recipe may name a renderer `style`, `grain` and
`vignette`.

The contrast test failed on its first run and the colours were wrong, not the
test: every theme's `outline` sat below the 3:1 boundary floor and is now above
it on all three surfaces. The reference pack was corrected with them.

Palettes: six distinct accents, all eight text/background pairs above 4.5:1.
Wallpapers: assets/wallpapers/themes/*.webp, 4K WebP, 558-578 KB, luminance
0.058-0.121. 3,268 tests, OK.
```

## The follow-on commit

```text
feat: per-theme sounds, the left sidebar's panels, and a self-check

gen_sounds.py synthesizes notification, volume and switch for each of the six
packs from one voice per theme, 48 kHz/16-bit/mono, and all six sounds.json
documents now enable them at 0.32 instead of shipping silence.

The left sidebar's media, pictures, quote and assistant panels are drawn by
PureLeftPanel.qml from rules left_panels.js decides, and fed by
shell_local_panels.py: a read-only folder scan that refuses a symlink and a
FIFO, a quote file that is allowed to be absent, and an assistant that refuses
any host that is not loopback before it opens a socket.

iarch-check answers "is this checkout installed and working here" in one
read-only command and runs as step 29 of install.sh, so a fresh install either
ends with it passing or names the step to re-run. docs/LIVE-TEST.md is the
path from a bare Arch install to a verified session.
```

Copyright (C) 2026 Safari — GPL-3.0-or-later
