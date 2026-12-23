# Fixup execution checklist

This log tracks the requested Settings diagnostics and install-readiness sweep. A checkbox is ticked only after implementation, tests, and a commit exist.

## 1. Settings diagnostics
- [ ] Global Python/thread exception hooks, timestamped secure log with app/GTK/libadwaita versions, actionable non-closing dialog, Copy details and Open log.
- [ ] Capture GLib/Gtk/libadwaita critical messages and show diagnostics dialog.
- [ ] `iarch-settings --debug` terminal logging.
- [ ] `iarch-doctor settings`: PyGObject, GTK4/libadwaita typelibs, icon theme/fonts; exact distro package names, read-only.

## 2. Startup self-check
- [ ] Missing PyGObject/GTK yields one plain actionable message, no traceback.
- [ ] Tests cover missing/partial typelibs and package recommendations.

## 3. Premium tracker open items
- [ ] Automatic wallpaper slideshow and time-of-day scheduling, explicit reversible lifecycle.
- [ ] Wallpaper/theme Settings UI acceptance and pack matrix coverage.
- [ ] Guarded video live-wallpaper apply with verified daemon interface and resource guards.
- [ ] Fake tests for live-dependent behavior; document precise UNTESTED-LIVE steps.

## 4. Install/release gates
- [ ] Installer/package/runtime and Settings popup regression scan.
- [ ] Run repository gates; update reports/tracker.
- [ ] Commit completed changes to this branch, push this branch, open PR, and record links/status in `docs/PART-REPORT-FIXUP.md`.
