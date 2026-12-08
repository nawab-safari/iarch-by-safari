# PDF completion status — checked 2026-12-05 against `86dd79a` plus this turn's work

Reading `iArch-Dynamic-Themes-AI-Prompt-NonStop.pdf` (34 pages) task by task against this
tree. Every row below was checked with a command; nothing is inferred from the repo's own
prose, because two of those documents overclaim and two underclaim.

**Verdict (updated 2026-12-05, last pass: sounds, left panels, self-audit, installer):
48 of 51 rows built, 2 partial, 1 not built.** Three passes have landed since the first
reading: the six Dynamic packs, then the per-theme sounds and the left sidebar's three
optional panels, then the self-audit script and the installer step that checks the packs on
the machine they will run on. The Part 5 row that used to collapse five tasks into one is
now five rows, which is why the table has 51 rows rather than 47. One row is still not
built, and two are partial; all three are listed at the end of this file with the reason.

The older `docs/AUDIT-PDF-DYNAMIC-THEMES.md` is out of date — it was written at `cd5d3b0`
before Parts 1–7 of `docs/ROADMAP.md` landed, and it says Part 3 has 5 of 9 tasks
unstarted. All nine now exist.

## The gap that mattered, and is now closed

**The six Dynamic theme packs did not exist.** Part 5 asks for Ember, Gold Noir, Violet
Dusk, Forest Mist, Mauve Eclipse and Crimson Flow, each a `data/themes/<id>/` directory
pack. The tree had **one** directory pack, `dynamic-reference`, the reference fixture that
`theme_packs.find_dynamic()` refuses on purpose, and the six names lived only as status rows
in `data/design/themes.json`.

They exist now. Each is seven validated documents plus one procedural wallpaper recipe,
generated from a single table by `iarch/cli/dynamic_packs.py`; each renders a wallpaper
through `gen_wallpapers.py`; each carries the 25-item parity checklist in
`docs/themes/<id>.md`. `data/design/themes.json` records all six as **partial**, because
nobody has looked at one on a screen — see `docs/PART-REPORT-PDF5.md` and `THEM-01`.

## Task by task

| Part | Task | State | Check |
| --- | --- | --- | --- |
| 1 | 1 Engine decision | **Built** | `docs/THEMES-ARCHITECTURE.md`, `scripts/iarch-shell-switch.sh` |
| 1 | 2 Pack format | **Built** | 8 `data/schemas/theme-pack*.json` |
| 1 | 3 Repo layout | **Built** | `iarch/shell/{components,services,runtime,surfaces}` |
| 1 | 4 Extend `iarch-theme` | **Built** | `iarch/cli/theme.py`, `theme_pack_*.py` |
| 1 | 5 State and records | **Built** | `theme_records.py`, `data/design/themes.json` |
| 1 | 6 Legal/asset policy | **Built** | `THIRD_PARTY_NOTICES.md`, `branding/notices.json` |
| 1 | 7 Milestones and gates | **Built** | `docs/ROADMAP.md` Parts 1–7 |
| 1 | 8 Tests | **Built** | `tests/test_theme_pack_*.py` |
| 2 | 1 Shell skeleton | **Built** | `ShellCore.qml`, `shell.qml` |
| 2 | 2 Services | **Built** | 68 files in `iarch/shell/services/` |
| 2 | 3 Component library | **Built** | 34 files in `iarch/shell/components/` |
| 2 | 4 Theme runtime | **Built** | `Theme.qml`, `ThemeRuntime.qml`, `projection.js` |
| 2 | 5 Motion library | **Built** | `components/motion/` (11 files) |
| 2 | 6 Fonts and icons | **Built** | `iarch/shell/assets/fonts/`, `Icon.qml` |
| 2 | 7 Quality/perf/battery | **Built** | `quality.js`, `Performance.qml` |
| 2 | 8 Doctor and docs | **Built** | `iarch/cli/iarch_doctor.py`, `docs/SHELL-SERVICES.md` |
| 2 | 9 Tests | **Built** | `tests/test_shell_*.py` |
| 3 | 1 Top bar, five variants | **Built** | `surfaces/bar/` — hex, pills, center, wide-stats, wide-bell |
| 3 | 2 Overview | **Built** | `surfaces/overview/` |
| 3 | 3 Launcher | **Built** | `surfaces/launcher/` |
| 3 | 4 Media dock + spectrum | **Built** | `surfaces/media/`, `services/Visualizer.qml` |
| 3 | 5 OSD and popups | **Built** | `surfaces/osd/` |
| 3 | 6 Lock screen and idle | **Built** | `.config/hypr/hyprlock.conf`, `iarch/cli/render_hyprlock.py` |
| 3 | 7 Power menu | **Built** | `surfaces/power/` |
| 3 | 8 Window + layer rules | **Built** | `gen_layer_rules_lua.py`, `.config/hypr/generated/layer_rules.lua` |
| 3 | 9 Tests and docs | **Built** | `docs/SURFACES.md` |
| 4 | 1 Right sidebar | **Built** | `surfaces/sidebar/` — battery, network, audio, media, system, display, bluetooth |
| 4 | 2 Toasts and media popups | **Built** | `surfaces/notifications/`, `services/MediaCard.qml` |
| 4 | 3 Left sidebar, three panels | **Built** (unseen on a screen) | `surfaces/sidebar/PureLeftPanel.qml` + `left_panels.js`; the media card, categorised pictures, the quote card and the assistant; `services/LeftPanel.qml` scans `~/Pictures` read-only and reaches a **local** model only. `tests/test_shell_left_panels.py` (44 tests) |
| 4 | 4 On-screen keyboard | **Not built** | `surfaces/osk/` holds a README only. `KB-*`/`ENG-*` never resolved `wtype` for Hyprland, which is why it stopped |
| 4 | 5 Small tools | **Built** | to-do, timer and stopwatch drawn, plus the picture picker in the media panel: `shell_local_panels.py pictures`, 4 image types, 60 pictures, symlinks and FIFOs refused |
| 4 | 6 Shortcuts and IPC | **Built** | `iarch.shortcuts` / `iarch.diagnostics` / `iarch.performance` handlers |
| 4 | 7 Tests and docs | **Built** | 27 sidebar tests, `docs/SURFACES.md` |
| 5 | 1 Six packs written, previewed, validated | **Built** | `data/themes/{ember,gold-noir,violet-dusk,forest-mist,mauve-eclipse,crimson-flow}/` — `iarch-theme validate` passes on all six |
| 5 | 2 `gen_wallpapers.py` renders one per theme | **Built** | `assets/wallpapers/themes/*.webp`, 4K WebP, 558–578 KB, luminance 0.058–0.121 |
| 5 | 3 Contrast, variants, surface registration | **Built** | `tests/test_dynamic_packs.py` — 34 tests |
| 5 | 4 Pack-level apply on a temp HOME, six times | **Built** (renderer) | the same 13 outputs from every pack; the live transaction is `ENG-25` |
| 5 | 5 Honest statuses, parity checklists | **Built** (status `partial`) | `docs/themes/<id>.md`, 25 rows each, every Result `not yet compared` |
| 6 | 1 Hyprland per theme | **Built** | `session_theme.render_hypr_theme` emits Lua, not the `theme.conf` the PDF asks for |
| 6 | 2 App theming per theme | **Built** | `apps.json` schema, `render_gtk_css.py`, Kvantum |
| 6 | 3 Synthesized per-theme sounds | **Built** (unheard on a speaker) | `iarch/cli/gen_sounds.py` writes 18 WAVs from one recipe per theme, 48 kHz/16-bit/mono; all six packs ship them enabled at volume 0.32; `gen_sounds.py --check` is in CI |
| 6 | 4 Theme switch pipeline | **Built** | `theme_pack_apply.py` — journal, verify, roll back |
| 6 | 5 Per-theme extras | **Partial** | per-theme variants land; cursor and font swap per theme do not |
| 6 | 6 Tests | **Built** | `tests/test_theme_pack_apply.py` (24 tests) |
| 7 | 1 Settings Themes page | **Partial** | `services/themes.py` exists and `appearance.py` lists presets; **no dedicated Themes page** — there is no `pages/themes.py` |
| 7 | 2 Shortcuts | **Built** | `Super+H` glass overlay, `surfaces/shortcuts/`, `test_shell_shortcuts_surface.py` |
| 7 | 3 Installer installs all themes | **Built** | `install.sh` "Dynamic theme packs" step validates all six on the machine, reads every sound as a WAV, and prints the two commands that pick one |
| 7 | 4 Doctor, docs, README | **Built** | `iarch-doctor`, `docs/`, `README.md` |
| 7 | 5 QA and CI | **Built** | `.github/workflows/iarch-checks.yml`, **3,268 tests** |
| 7 | 6 Self-audit script | **Built** (never run on hardware) | `tools/iarch_check.py` + `scripts/iarch-check.sh`: read-only, no root, `ok`/`warn`/`fail` per finding with the command that fixes it, `--json` for a bug report; `tests/test_iarch_check.py` (18 tests) |
| 7 | 7 Release | **Built** | `VERSION` 0.7.7, `CHANGELOG.md` |

## What is still missing

1. **The on-screen keyboard** (Part 4/4) — the one row still **not built**.
   `surfaces/osk/` is a README. The PDF's `wtype` is not a keystroke injector Hyprland
   implements, so the injector has to be chosen and verified on a compositor first; a
   keyboard that draws keys nothing can press is a worse result than a README that says so.

Two rows are **partial**:

2. **A dedicated Themes page in Settings** (Part 7/1). `services/themes.py` exists and
   `appearance.py` lists the presets, but there is no `pages/themes.py`. The six packs are
   reachable from `iarch-theme list` and `iarch-theme apply`, not from a window.
3. **Per-theme cursor and font** (Part 6/5). The font half works: every pack names its
   families and `theme_pack_render` writes them through `gen_fontconfig.py`. The cursor half
   stays partial for the reason `theme.py`'s own docstring gives — no runtime way to set the
   cursor per theme is verified against the toolkit releases in use, and every preset ships
   the same Bibata theme, so a switch would be a claim rather than a change.

`iarch-check` (Part 7/6) is built and tested against a fake checkout but has never run on an
installed machine; that is `VA-11` in `docs/UNVERIFIED.md`, not a missing feature.

## Also true today

* Suite: **3,268 tests, OK, 213 skipped** (213 skips are the QML engine and the tools this
  sandbox does not carry; each skip prints the reason its probe returned).
* Every claim that needs a session is still open in `docs/UNVERIFIED.md` — **122 rows**,
  up from 111 because this pass added `PANEL-01` to `PANEL-03` and `VA-11` instead of
  quietly absorbing them.
  Nothing in Part 3 or 4 has been drawn on a real compositor, and the sounds have never
  been heard on a speaker (`THEM-06`).
* The one command to run first on a real machine is `./scripts/iarch-check.sh`, which is
  also a step of `install.sh`. Its output is what a bug report should paste.
* The PDF's keybinding table is wrong for this repo in four places; see
  `docs/AUDIT-PDF-DYNAMIC-THEMES.md` §1, which is still accurate on that point.
