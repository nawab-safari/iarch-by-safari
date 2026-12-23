# Premium Customization PDF — Part 5: Navbar and Dock

## Acceptance status

**Partially implemented; not complete.** The repository has a schema-derived Noctalia Bar, Dock & Panels Settings page, a data-driven bar designer with six presets, a widget catalog, preview and rollback support. This turn adds four dock preset records, validates each field against the pinned Noctalia key/value contract, and adds a dock preset apply/rollback service with a ten-second undo window. Dock preset tile selection and a guarded Undo action are now wired into the Settings UI; a textual pre-apply geometry summary is now included; a graphical before/after preview remains absent. Live fidelity, motion/performance profiling and screenshot comparison remain open.

## Evidence

- Bar presets: `island`, `notch-centre`, `split-pills`, `dock-bottom`, `minimal`, `dynamic` in `data/design/bar-presets.json`.
- Added dock presets: `compact`, `balanced`, `magnified`, `workspace` in `data/design/dock-presets.json`.
- `bar_design.dock_preset_ids()` and `check_dock_preset()` validate records against `data/design/noctalia.json`; tests confirm all four presets pass the pinned schema contract.
- Focused tests: `tests.test_bar_designer`, `tests.test_shell_bar_surface`, and `tests.test_shell_sidebar_surface`; the earlier focused run passed 113 tests across those surfaces plus Kitty and Apps checks.
- Latest full discovery after the dock preview summary and Files page updates: **3,769 tests passed, 222 skipped**.

## Remaining

- Add a before/after dock preview beside the preset tiles; apply/rollback and guarded timed undo are wired.
- Validate widget availability and layout fidelity against the user's installed Noctalia version; profile animation/performance and confirm reduced-motion behavior live.
- Capture representative screenshots and run the full suite after integration.

No shell config was written by this change. Noctalia IPC/live visuals remain UNTESTED-LIVE.
