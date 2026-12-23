# Premium Customization PDF — execution tracker

Source: user-provided `iArch-Premium-Customization-AI-Prompt.pdf` (seven parts). The PDF's part numbers are **not** the same as the repository's `docs/ROADMAP.md` Parts 4–7; this tracker follows the PDF topics. Existing repository work is reusable but is not treated as proof of PDF acceptance without matching tests and implementation.

## Overall status

The repo has substantial related work for Look Core, fish, Kitty, Settings, and the Dynamic shell surfaces. The PDF's distinct Thunar, complete bar/dock, full static wallpaper manager, eight complete look packs, and live-wallpaper application require separate implementation/review. Full PDF completion is **in progress, not complete**.

## Part 1 — Look Core
- [x] Look record/projection, safe template engine, `iarch-look` CLI, Apps/Terminals Settings page, palette helpers: existing work documented in `docs/PART-PROGRESS-P1.md` and `docs/PART-REPORT-P1.md`; re-audit against PDF requirements still needed.
- [x] Re-audited the PDF acceptance against app status/preview/revert actions, strict per-app switches, transactional dry-run/apply rollback, palette exporters and current tests. `app_settings.load()` now rejects unknown IDs/non-boolean values in both apps.json and settings.json; setters reject truthy non-booleans. Focused proof: `tests.test_premium_look_core`, `tests.test_premium_apps_page`, `tests.test_premium_look_cli`, `tests.test_premium_palette`.

## Part 2 — fish and prompt
- [x] Fish customization and prompt presets exist; see `docs/PART-PROGRESS-P2.md` and `docs/PART-REPORT-P2.md`.
- [x] Added palette-derived `LS_COLORS` and `EZA_COLORS` defaults that preserve user-defined values; renderer test added (`tests.test_shell_customization`).
- [x] Filled requested Git, package manager, systemd, navigation, editor and iArch CLI abbreviations; defaults do not replace existing abbreviations.
- [x] Added `bak`, bounded `up`, `ports`, `psg`, localhost-only `serve`, optional-fzf `fselect`/`cdir`, palette `colors`, and confirmation-gated `fkill` helpers with template assertions.
- [x] Added `iarch-extract` with bounded ZIP/tar handling, traversal/link/special-file rejection and no-overwrite destination; tests cover valid and hostile archives.
- [x] Added five named prompt design presets plus Pure Fish fallback, ASCII alternatives, active-look palette and common context/status modules in rendered TOML samples; fake-tested `fc-match` detection is implemented; live fontconfig verification and runtime prompt application remain open.
- [ ] Focus-aware notice suppression is implemented using active-window JSON with fake/template coverage; verify actual classes and fish event behavior live. Remaining runtime fish/Starship validation remains UNTESTED-LIVE.

## Part 3 — Kitty
- [x] Modular Kitty configuration, schema-backed controls, directive registry, safe helpers, settings docs and fake-runner tests; built-in powerline tab bar is the safe fallback, and cursor trail is configurable. See `docs/PART-REPORT-PDF-P3.md`.
- [ ] Kitty parser/runtime, visual and GTK live checks remain UNTESTED-LIVE.

## Part 4 — Thunar
- [x] Added an opt-in/shared-engine Thunar manifest and scoped GTK3 stylesheet adapter; CSS-comment block merge preserves unrelated user rules. Added a schema-backed four-preset record.
- [x] Four palette/density presets now have a Files-page tile action; apply uses an atomic, CSS-marker merge and protects Undo from stale user edits.
- [x] Standard-folder bookmarks can be merged and removed by exact URI lines while preserving all other user entries.
- [x] Hidden-files preference read/set/undo uses bounded argv-only xfconf calls; optional thumbnailer binaries and existing action XML are reported read-only.
- [x] Added a dedicated Choose a folder Settings page for preset, hidden-file, bookmark and capability controls.
- [x] Added fixed-ID custom action merge/removal; malformed XML is refused, unrelated actions preserved, and tests cover idempotence and preservation.
- [x] Managed `<Primary><Alt>o` accelerator merge/removal is implemented; it refuses a key already assigned elsewhere and preserves unrelated lines.
- [ ] Live validation of UCA/GTK/xfconf behavior remains UNTESTED-LIVE. GTK/Thunar selector behavior remains UNTESTED-LIVE; see `docs/PART-REPORT-PDF-P4.md`.

## Part 5 — Navbar and Dock
- [x] Existing implementation audit confirms a schema-derived Bar/Dock Settings page and bar designer with six validated presets, widget catalog, preview and rollback.
- [x] Added four dock preset records, pinned-schema validation and a transactional apply/rollback service with ten-second undo (`compact`, `balanced`, `magnified`, `workspace`).
- [x] Dock preset tile selection and guarded Undo are wired into the Bar/Dock page.
- [ ] Before/after preview, live adapter fidelity, motion/performance and screenshot comparison remain open. See `docs/PART-REPORT-PDF-P5.md`.

## Part 6 — Themes and Background Images
- [x] Existing theme-pack schema validation, bounded archive import/export and reversible theme transactions audited; see `docs/PART-REPORT-PDF-P6.md`.
- [x] Added safe local raster library import, thumbnails, output assignment records and slideshow manifests with strict bounds (`iarch/cli/wallpaper_library.py`, `tests/test_wallpaper_library.py`).
- [x] Added validated, bounded local-time schedule records with a data-only resolver (`save_time_schedule`, `scheduled_image`) and tests for time validation, missing assets and midnight wrap. Scheduling data does not itself apply wallpapers.
- [x] Added immutable optimized WebP derivatives with low-resource/balanced/high-quality profiles; Files Settings can list library IDs and create a balanced derivative without altering originals.
- [ ] Confirm eight PDF pack IDs/matrix; add file chooser import, complete theme gallery, transitions and applying optimized assets to the compositor. Settings can manually apply the current time slot through the guarded adapter.
- [x] Added an explicit, reversible user-scoped systemd timer for local-time schedules and bounded-interval slideshows (`iarch/cli/wallpaper_scheduler.py`); fake systemd/compositor tests cover enable/disable ownership and interval/index behavior. This has not been exercised against a live user systemd session.

## Part 7 — Live Wallpapers
- [x] Added help-gated `iarch-livewall doctor/apply/restore` CLI and Files Settings controls. It validates an image from the bounded local library, verifies installed help before mutation, queries daemon responsiveness and refuses unsupported flags; fake-runner tests cover the advertised capability matrix.
- [x] Added constrained ffprobe/ffmpeg video ingest and 1080p VP9 derivative generation (`iarch/cli/live_assets.py`); source is preserved and command calls are argv-only, bounded and timed.
- [ ] Video playback/application remains deliberately unavailable: the repository has no verified installed-daemon video command contract, so the guarded client accepts only verified still-image assets. The 10-minute, 3840×2160, 250 MiB input/output caps limit ingest/transcode exposure, but runtime memory/battery policy and safe video apply still need an upstream-verified interface before implementation.
- [x] Added schedule/slideshow timer lifecycle as noted in Part 6; fake tests only, no actual user-systemd or compositor run.
- [ ] `awww` runtime, real output mapping, transition behavior, cache restore and Settings GUI remain UNTESTED-LIVE; see `docs/PART-REPORT-PDF-P7.md`.

## Gates and honesty
- [x] Full discovery after the latest code changes: 3,791 tests passed, 151 skipped; all six shell-suite commands, generated-file/branding/schema/icon/naming/contrast checks, syntax checks and `git diff --check` pass. ShellCheck could not run because its binary is unavailable in this sandbox.
- [ ] Final full PDF gate remains blocked by remaining Part 4 acceptance and UNTESTED-LIVE desktop checks.
- [ ] Real GTK/Thunar/Hyprland/Quickshell/awww session testing and screenshots remain UNTESTED-LIVE until performed on a live session.
- [ ] Do not mark complete merely because earlier repository reports use overlapping part numbers; record actual proof and gaps here.
