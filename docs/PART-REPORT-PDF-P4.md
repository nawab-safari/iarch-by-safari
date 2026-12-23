# Premium Customization PDF — Part 4: Thunar

## Acceptance status

**Partially implemented; not complete.** Added a Thunar template manifest and palette-driven, Thunar-window-scoped GTK3 CSS output. It merges a CSS-comment managed block into the existing GTK stylesheet and preserves user rules outside the block; tests exercise rendering and merge behavior. The existing Apps page provides status/preview/revert affordances through the shared look engine. The four GTK3 stylesheet presets are now available in the Apps page and apply/undo through the Thunar service, with stale-undo protection and atomic backups. Standard-folder bookmarks now have a reversible-by-operation merge/remove control that preserves unrelated lines; removal only deletes exact Home/Downloads/Desktop URI records. The Apps/Files group now reads and sets Thunar's existing `last-show-hidden` boolean via argv-only xfconf calls, with stale-checked Undo; optional thumbnailer binaries and existing action XML are reported read-only. A dedicated `Choose a folder` Settings page now exposes the presets, hidden-files control, bookmark management, thumbnailer detection and read-only action-file status. Managed custom action merge/removal now uses one fixed unique ID, preserves unrelated actions, refuses malformed XML and is idempotence-tested. A fixed Ctrl+Alt+O accelerator can be merged/removed with conflict detection and preservation of unrelated accelerator records. Thunar UCA parser, GTK selectors and xfconf version semantics remain UNTESTED-LIVE.

## Safe implementation boundary

Thunar version, GTK version, xfconf schema, action XML format and bookmark semantics must be verified against authoritative local/upstream versioned interfaces before writing user files. Any implementation should preserve unrelated XML/config bytes, use the existing atomic backup/rollback store, avoid overwriting user bookmarks/actions and present unavailable capabilities as unavailable. The CSS adapter uses only the GTK3 managed stylesheet mechanism and does not guess at xfconf, action XML, bookmark or accelerator formats. Thunar/GTK selector behavior is still UNTESTED-LIVE.

## Verification

- `tests.test_premium_look_core` verifies CSS marker replacement and that rendering the Thunar adapter preserves pre-existing GTK CSS; `tests.test_data_files` checks schema coverage; `tests.test_naming_audit` passes.
- Latest full discovery after the Files page, xfconf control, bookmarks, custom-action/accelerator manager and capability reports: **3,769 tests passed, 222 skipped**. Focused tests cover four-preset application, marker merge, user-file preservation, stale Undo, XML preservation/idempotence, malformed XML refusal and accelerator conflict handling.

## Remaining acceptance

- Verify UCA XML fields and accelerator-map handling against the installed Thunar release; current action uses the fixed `xdg-open %f` command and selector/behavior semantics are UNTESTED-LIVE.
- Review/verify localization and package integration for the new Files page.
- Run a live Thunar session and confirm CSS selection, xfconf behavior, bookmark reload, action menu and accelerator behavior.
