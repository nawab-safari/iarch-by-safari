# PDF completion status — checked 2026-12-05 against `e146aa4`

Reading `iArch-Dynamic-Themes-AI-Prompt-NonStop.pdf` (34 pages) task by task against this
tree. Every row below was checked with a command; nothing is inferred from the repo's own
prose, because two of those documents overclaim and two underclaim.

**Verdict: the PDF's seven parts are NOT complete.** 41 tasks: **31 built, 3 partial,
7 not built.** Of the 7 missing, one is the whole point of Part 5 and cannot be faked.

The older `docs/AUDIT-PDF-DYNAMIC-THEMES.md` is out of date — it was written at `cd5d3b0`
before Parts 1–7 of `docs/ROADMAP.md` landed, and it says Part 3 has 5 of 9 tasks
unstarted. All nine now exist.

## The one gap that matters

**The six Dynamic theme packs do not exist.** Part 5 asks for Ember, Gold Noir, Violet
Dusk, Forest Mist, Mauve Eclipse and Crimson Flow, each a `data/themes/<id>/` directory
pack. The tree has **one** directory pack, `dynamic-reference`, which is the reference
fixture and is deliberately refused by `theme_packs.find_dynamic()` for apply or export.

    $ find data/themes -name theme.json
    data/themes/dynamic-reference/theme.json

The six names exist only as status rows in `data/design/themes.json`. So the engine, the
pack format, the validators, the surfaces and the Settings wiring are all built — and
there is nothing to switch between. This is Part 5 Task 1 of 5, and Parts 5, 6 and 7 all
depend on it.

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
| 4 | 3 Left sidebar, three panels | **Partial** | drawn: today, tasks, timer, stopwatch. **Missing: media / pictures / quote panels and the assistant panel** |
| 4 | 4 On-screen keyboard | **Not built** | `surfaces/osk/` holds a README only. `KB-*`/`ENG-*` never resolved `wtype` for Hyprland, which is why it stopped |
| 4 | 5 Small tools | **Partial** | to-do, timer and stopwatch are drawn; picture picker absent |
| 4 | 6 Shortcuts and IPC | **Built** | `iarch.shortcuts` / `iarch.diagnostics` / `iarch.performance` handlers |
| 4 | 7 Tests and docs | **Built** | 27 sidebar tests, `docs/SURFACES.md` |
| 5 | 1–5 Six packs, wallpapers, contrast, parity, statuses | **Not built** (1 of 5 partial) | `gen_wallpapers.py` and the validators exist; **the six packs do not** |
| 6 | 1 Hyprland per theme | **Built** | `session_theme.render_hypr_theme` emits Lua, not the `theme.conf` the PDF asks for |
| 6 | 2 App theming per theme | **Built** | `apps.json` schema, `render_gtk_css.py`, Kvantum |
| 6 | 3 Synthesized per-theme sounds | **Not built** | `shell_sound.py` plays them; no generator exists, and `sounds.json` ships disabled |
| 6 | 4 Theme switch pipeline | **Built** | `theme_pack_apply.py` — journal, verify, roll back |
| 6 | 5 Per-theme extras | **Partial** | per-theme variants land; cursor and font swap per theme do not |
| 6 | 6 Tests | **Built** | `tests/test_theme_pack_apply.py` (24 tests) |
| 7 | 1 Settings Themes page | **Partial** | `services/themes.py` exists and `appearance.py` lists presets; **no dedicated Themes page** — there is no `pages/themes.py` |
| 7 | 2 Shortcuts | **Built** | `Super+H` glass overlay, `surfaces/shortcuts/`, `test_shell_shortcuts_surface.py` |
| 7 | 3 Installer installs all themes | **Partial** | `install.sh` installs and links everything; the six Dynamic packs do not exist to install |
| 7 | 4 Doctor, docs, README | **Built** | `iarch-doctor`, `docs/`, `README.md` |
| 7 | 5 QA and CI | **Built** | `.github/workflows/iarch-checks.yml`, 2,964 tests |
| 7 | 6 Self-audit script | **Not built** | no audit script; `tools/naming_audit.py` is a naming lint, not this |
| 7 | 7 Release | **Built** | `VERSION` 0.7.6, `CHANGELOG.md` |

## What the seven missing items would need

1. **The six packs** (Part 5, and Parts 6–7 behind them). Each is a `data/themes/<id>/`
   directory of seven validated JSON documents plus wallpapers and sounds. The reference
   pack and its validator already define the shape, so this is data and generators, not
   engine work. It is the largest single remaining item.
2. **On-screen keyboard** (Part 4/4). Blocked on a keystroke injector that Hyprland
   actually implements; the PDF's `wtype` does not.
3. **Synthesized notification sounds** (Part 6/3). A generator plus six sets.
4. **Left-sidebar media / pictures / quote panels and the assistant panel** (Part 4/3, 4/5).
5. **A dedicated Themes page** in the Settings app (Part 7/1).
6. **The self-audit script** (Part 7/6).
7. **Per-theme cursor and font swap** (Part 6/5).

## Also true today

* Suite: **2,964 passed, 203 skipped, 13,862 subtests** at `e146aa4`.
* Every claim that needs a session is still open in `docs/UNVERIFIED.md` — 111 rows.
  Nothing in Part 3 or 4 has been drawn on a real compositor.
* The PDF's keybinding table is wrong for this repo in four places; see
  `docs/AUDIT-PDF-DYNAMIC-THEMES.md` §1, which is still accurate on that point.
