# Part 4 design — Settings app, About and Contact

## Intent

Deliver a usable GTK/libadwaita Settings application for the settings and visual controls introduced in Parts 1–3. Keep the app data-first: page plans describe the interface; one renderer constructs widgets; services own state, validation and side effects. Do not let page callbacks write configuration directly. The About legal sections and Contact/Portfolio entries are records rendered from shared data, not hand-maintained parallel lists.

## User journey

- Launch the app from the installed command or desktop entry; if the GTK stack is unavailable, exit cleanly with a specific, actionable diagnostic rather than crashing.
- Navigate fifteen grouped pages using a split view/sidebar or search. Keyboard users can focus navigation, search, controls and actions in a predictable order; search returns ranked results with a clear empty state.
- Change controls with immediate local preview where safe, then Apply. Cancel, Reset and Undo restore the prior saved state through the same transactional settings store.
- Inspect licensing and third-party notices from About, and use the Contact/Portfolio page to open only allowlisted URLs.
- A missing optional command or unsupported capability must be represented as **unverified** with its reason, never silently rendered as disabled/off.

## Architecture and state

- Page definitions are serializable plans; widgets are rendered by the shared renderer from a pinned, tested GTK/libadwaita API record.
- Each control binds to a validated settings path. The settings store migrates older versions, writes atomically, retains rollback state, and reconciles deprecated coarse toggles into the current single source of truth.
- Services perform probing, applying, links, licensing, and other side effects. UI plans do not shell out or mutate files.
- About and Contact pages consume `data/licenses.json` and the contact record. The notices generator remains the authoritative source chain.
- Design roles/tokens are data-backed. Respect reduced motion, scalable text, keyboard access, and contrast; avoid conveying state by color alone.

## Visual system

Use repository glass surfaces and semantic roles rather than ad hoc colors. Maintain readable text contrast on translucent surfaces, visible focus indicators, minimum comfortable control sizing, and clear hierarchy. Use a consistent title/subtitle/row rhythm and avoid unnecessary animation. Reduced-motion mode suppresses nonessential transitions. Missing data and unavailable capabilities get explicit explanatory states.

## Boundaries

Part 4 owns the settings app, its shared renderer, About and Contact/Portfolio. It does not redesign the shell or implement new upstream behavior. The app reports unsupported/unavailable functionality honestly. Only APIs recorded in `data/design/adwaita.json` may be used; upgrade the record from pinned headers before relying on additional toolkit APIs.

## Acceptance and verification plan

- Every visible string and settings path is covered by the Part 4 acceptance checks; intentionally unreachable metadata/state paths have explicit rationale.
- About and notices are generated from one data source and generator drift is checked.
- Renderer, plans, services, packaging, accessibility/reduced-motion styling, icon assets and i18n have focused tests.
- Run the full test suite and repository gates after focused checks. Live GTK interaction, API misuse detection and visual contrast on the target desktop remain UNTESTED-LIVE unless performed in an actual session.
