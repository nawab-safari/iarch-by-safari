# surfaces/sidebar-right — the machine: power, network, sound, media, system, display and bluetooth.

## Purpose

The right sidebar, drawn from `../sidebar/PureSidebar.qml` with `side: "right"`. Both
sidebars share one surface and one rule module because they differ only in which rows
they show; two copies of the same grouping and formatting would be two answers to the
same question.

## Inputs

The adapter's `services` and the pack's `order` of group ids (`battery`, `network`, `audio`, `media`, `system`, `display`, `bluetooth`).

## Outputs

`rowRequested(id)`. The sidebar reads nothing and runs nothing; every string a row shows
is decided in `../sidebar/sidebar_rows.js`, where a test can read it.

## The rule worth knowing

**A missing measurement is not a zero.** A CPU percentage with no second sample to compare
it to is `Unavailable`, never `0%`; a battery with no level is `Unavailable`; and a
service that cannot report its state says `Unknown` rather than `Off`. Part 4 set this
rule for the settings window and it has now reached the shell three times, because "off"
and "nobody knows" look identical to a person and mean opposite things.

A row whose service is missing still appears, saying `Unavailable`. A row that vanishes
is a row a person looks for and cannot find, and they cannot tell whether the sidebar is
broken or the battery is.

## Tests

`tests/test_shell_sidebar_surface.py` — 27 tests across both sidebars.

**UNTESTED-LIVE.** Neither sidebar has been drawn on a session.

Copyright (C) 2026 Safari — GPL-3.0-or-later
