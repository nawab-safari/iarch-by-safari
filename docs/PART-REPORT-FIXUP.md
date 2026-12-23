# Settings diagnostics and wallpaper fixup report

**Status: PARTIAL.** The implemented Settings diagnostics, startup checks, guarded still-wallpaper operations, and automatic wallpaper scheduling are built and fake-tested. Video wallpaper playback/apply and live desktop verification remain incomplete; they are explicitly not claimed as done.

## Completed

- Installed global Python and thread exception hooks plus GLib critical handlers for Settings. Diagnostics append timestamped records to `~/.local/state/iarch/settings-error.log`, create private state directories/files (`0700`/`0600`), record application and GTK/libadwaita versions, and offer a non-silent dialog with **Copy details** and **Open log**.
- Added `iarch-settings --debug` terminal logging. Missing PyGObject/GTK exits with one actionable package message and no traceback.
- Added read-only `iarch-doctor settings` checks for PyGObject, GTK4/libadwaita typelibs, the icon theme and Noto font resolution, with exact package-name sets for the repository's Arch and Fedora targets.
- Added fake-tested user-scoped automatic time-of-day scheduling and bounded slideshow cycling, with explicit enable/disable ownership checks. Settings exposes still-image apply, manual/automatic time schedules, slideshow enablement, and disable controls. Existing theme readiness and wallpaper status surfaces have UI acceptance coverage.
- Kept all wallpaper mutation behind the existing help/capability-gated still-image client. Video ingestion remains bounded and argv-only, but there is no claimed video playback implementation.
- Updated `docs/PREMIUM-PDF-TRACKER.md` and `docs/PART-PROGRESS-FIXUP.md` with implemented scope and open verification items.

## Partial / not implemented

- **Video wallpaper apply is not implemented.** No verified installed-daemon video command contract was available. The current video tool only probes and produces a bounded derivative (up to 10 minutes, 3840×2160, and 250 MiB). Those ingest caps do not provide runtime memory/battery safeguards. A video player/apply feature must remain disabled until its command interface, playback ownership, resource limits, and AC/battery policy can be verified and tested.
- **Full eight-pack visual acceptance remains open** in the premium PDF tracker; this task added Settings acceptance tests, not a live visual review of every pack.
- ShellCheck could not run because its binary was unavailable in this sandbox. Bash syntax checks and the repository's shell test suites did run.

## Verification performed

- Full test discovery: **3,791 tests passed; 151 skipped**.
- Focused diagnostics, startup, wallpaper scheduler/library/client, Settings UI, packaging, and copyright-header tests passed.
- Six repository shell test scripts passed: session installer, managed files, package audit, package state, shared library, and uninstall/rollback.
- Repository generated-file, brand, icon, schema/data tests, naming, contrast, wallpaper, shell configuration, translation, and dry-run application checks passed. `git diff --check` and shell syntax checks passed.
- This sandbox has no PyGObject (`gi` import unavailable), GTK desktop, compositor session, or live wallpaper daemon. No GTK dialog, timer activation, actual wallpaper application, restoration, or visual/theme behavior is represented as live-verified.

## UNTESTED-LIVE: exact desktop verification steps

Run these on a disposable/current supported Arch or Fedora graphical session, with a backed-up user configuration and a running supported wallpaper daemon:

1. Install the exact Settings packages printed by `iarch-doctor settings`, then run `iarch-doctor settings` and confirm PyGObject, GTK4/libadwaita typelibs, the icon theme, and font matches report correctly. Launch `iarch-settings --debug`.
2. In a developer/test-only session, deliberately emit one controlled Python exception and one GLib critical message. Confirm the Settings window stays open, each event is logged with versions and timestamp, the dialog appears, **Copy details** places the report on the clipboard, and **Open log** opens the file. Check `stat` reports mode `600` for the log and `700` for its private parent directory. Do not add a production crash trigger.
3. Import two small, known-good local images with `scripts/iarch-wallpaper.sh import`. Create a time schedule using `scripts/iarch-wallpaper.sh schedule <name> --slots '{"07:00":"<id1>","19:00":"<id2>"}'` and a slideshow using `scripts/iarch-wallpaper.sh slideshow <name> --interval 60 <id1> <id2>`.
4. Run `scripts/iarch-livewall.sh doctor`; verify the reported installed help/options match the local daemon. Apply a verified still image, confirm the target output, then run restore and confirm the previous cached image returns. Confirm unsupported options and a nonresponsive daemon cause no mutation.
5. Enable each schedule mode using `scripts/iarch-wallpaper-scheduler.sh enable <name>` and `enable-slideshow <name>`. Inspect the generated `iarch-wallpaper-scheduler.timer` and service with `systemctl --user cat`, verify local-time selection and the minimum slideshow interval, then disable with `scripts/iarch-wallpaper-scheduler.sh disable`. Confirm only the iArch-owned timer is removed and the wallpaper daemon remains running.
6. Open Settings → Appearance and Files & Folders. Verify theme-pack readiness filtering, current wallpaper status, apply/restore controls, schedule and slideshow controls, unsupported-backend messaging, icon rendering, and keyboard/accessibility behavior. Review the full eight-pack wallpaper/theme matrix and capture before/after screenshots.
7. Do not test video apply as an enabled feature: it is currently unavailable. If a verified upstream video interface is later selected, first test memory ceilings, playback termination, battery/AC policy, daemon ownership, suspend/resume, and restoration in an isolated session before exposing an apply control.

## Branch and PR

- Branch: `arena/6f626271-iarch-by-safari`
- Implementation commit: `f19ace8` — *Complete Settings diagnostics and wallpaper scheduling*
- Progress/tracker commit: `8964e13` — *Record verified Settings and wallpaper progress*
- Pushed to `origin`.
- Pull request: [#16 — Settings diagnostics and wallpaper scheduling](https://github.com/nawab-safari/iarch-by-safari/pull/16)
- PR is open; it has not been merged.
