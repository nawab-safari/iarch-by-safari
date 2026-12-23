# Fixup execution checklist

This log tracks the requested Settings diagnostics and install-readiness sweep. A checkbox is ticked only after implementation, tests, and a commit exist.

## 1. Settings diagnostics
- [x] Global Python/thread exception hooks, timestamped secure log with app/GTK/libadwaita versions, actionable non-closing dialog, Copy details and Open log (built; fake-tested; commit `f19ace8`).
- [x] Capture GLib/Gtk/libadwaita critical messages and show diagnostics dialog (handler/error path fake-tested; GTK dialog live behavior is UNTESTED-LIVE).
- [x] `iarch-settings --debug` terminal logging and launcher argument handling (CLI no-GTK behavior tested; live logging UNTESTED-LIVE).
- [x] `iarch-doctor settings`: PyGObject, GTK4/libadwaita typelibs, icon theme/fonts; exact Arch/Fedora package names; read-only (JSON/text paths tested).

## 2. Startup self-check
- [x] Missing PyGObject/GTK yields one plain actionable message, no traceback (tested in subprocess-style stderr capture).
- [x] Tests cover missing typelibs and exact package recommendations, including supported Arch/Fedora sets.

## 3. Premium tracker open items
- [x] Automatic wallpaper slideshow and time-of-day scheduling with an iArch-owned reversible user timer; fake systemd/compositor tests cover schedule selection, slideshow interval, ownership, and disable behavior.
- [x] Wallpaper/theme Settings UI acceptance for live-image apply, manual/automatic schedules, slideshow lifecycle, current wallpaper status, and theme selection readiness (acceptance tests pass). The separate full eight-pack matrix/visual review remains open in the premium tracker.
- [ ] Guarded video live-wallpaper apply with verified daemon interface and memory/battery runtime safeguards. Not implemented because installed video-player CLI contract and safe playback/resource control are not verified; ingest-only safeguards must not be represented as runtime playback safeguards.
- [x] Fake tests cover guarded still-image client and scheduling behavior. Precise live verification steps are recorded in `docs/PART-REPORT-FIXUP.md`.

## 4. Install/release gates
- [x] Installer/package/runtime and Settings popup regression scan: package lists/tests, startup stderr, focused Settings UI/reader action regressions, and all six repository shell test scripts pass; GTK popup remains UNTESTED-LIVE.
- [x] Run repository gates; update reports/tracker. Full Python discovery passed 3,791 tests with 151 skipped; generated-file, branding, schema, naming, icon, contrast, shell syntax, installer and `git diff --check` gates pass. ShellCheck was unavailable, so that CI gate remains an explicit limitation.
- [x] Pushed branch `arena/6f626271-iarch-by-safari` and opened PR [#16](https://github.com/nawab-safari/iarch-by-safari/pull/16); final report is `docs/PART-REPORT-FIXUP.md`.
