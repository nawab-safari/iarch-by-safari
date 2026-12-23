# Part 1 design — Apps and Terminals

- **Layout:** the existing Settings shell's searchable two-column surface; one card per app category, never a second window or second settings store. Each card has a 40 px icon badge, name and purpose, status chip, enable switch, then Preview / Open config folder / Revert actions.
- **Tokens:** use the existing UI record's 8 px spacing grid, radius tiers, type roles, icon theme and motion durations. No Part 1-specific CSS constants.
- **States:** themed (managed block matches rendered bytes), partly (app installed but only a subset is managed), off (user disabled it), not installed (safe skip, never install). Errors retain existing bytes and show the recovery hint; disabled controls have an accessible reason.
- **Motion:** existing 200 ms page/indicator motion; obey the shared reduce-motion setting. Preview is read-only and never writes.
- **Accessibility:** title, status and action labels are text; each icon-only affordance has an accessible name. Search includes all app cards.

Implementation status: the Apps and Terminals cards, shared look engine actions, preview/revert paths, icons and translations are now present. Fish and Kitty have managed adapters; cards without a verified adapter remain safely skipped and explain why. GTK rendering and the interactive revert flow remain UNTESTED-LIVE as recorded in `docs/UNVERIFIED.md`.
