# Premium Customization PDF — Part 6: Themes and Background Images

## Status

**Partially implemented; not complete.** Existing repository theme records and the dynamic-pack archive module provide schema validation, safe bounded import/export and reversible theme transactions. This pass adds an isolated local wallpaper library CLI with bounded raster verification, generated thumbnails, output assignments and slideshow records. No desktop wallpaper command is run by this library.

## Evidence

- `iarch/cli/wallpaper_library.py` enforces regular-file source, 40 MiB maximum input, image format allowlist, 100 MP cap, exclusive content-addressed import, 640 px previews, constrained output identifiers, assignment allowlist and 60-second–30-day slideshow interval.
- `scripts/iarch-wallpaper.sh` is an argv-preserving launcher.
- `tests/test_wallpaper_library.py` exercises import/thumbnail, symlink and size rejection, assignment validation and slideshow constraints.
- Added validated local-time schedule records and deterministic slot resolution with midnight wrap; schedules are data-only and cannot mutate the desktop.
- Added immutable WebP derivatives with three explicit resource/quality profiles; source originals are kept unchanged. The Settings Files page now lists verified library entries and offers balanced-profile optimization.
- The Files Settings page lists library images, offers optimization, exposes saved time schedules, and can manually resolve/apply the current slot through the guarded live-wallpaper adapter. No timer is silently installed or enabled.
- Focused schedule/optimizer/Settings tests pass. File-chooser import, automatic timer lifecycle, theme-gallery acceptance against the source PDF, and applying optimized derivatives to an actual compositor remain open/UNTESTED-LIVE.
- Full repository discovery after these changes: **3,774 tests passed, 222 skipped**.
- Existing `iarch/cli/theme_pack_archive.py` implements size-bounded pack import/export and path/link rejection; `theme_pack_apply.py` provides transaction/rollback behavior.

## Remaining acceptance

- Confirm the exact eight pack IDs/content required by the provided PDF and prove every pack is complete against its acceptance matrix; no new pack gallery/assignment UI has been added.
- Wire the library to a Wallpaper Settings page, output assignment/rotation scheduler, time-of-day changes and transitions, and profile-appropriate derived asset optimization.
- Arch and Fedora installer package sets now include the Settings GTK/PyGObject runtime, Pillow, Jinja, jsonschema and ffmpeg. Shell syntax and installer packaging tests pass; distro package resolution cannot be executed on this sandbox host.
