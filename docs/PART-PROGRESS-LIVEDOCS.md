# Live documentation update tracker

Each item remains unchecked until the implementation/documentation has been tested, committed, and pushed on this branch. This tracker records repository work, not live-machine validation.

- [x] Add the evidence-only first live report with verified command results, unknown machine fields, prior installer issues and current-code status labels.
- [x] Add matching dated/versioned verification status tables to README and live report, separating live checks, automated-only checks, and not-yet-verified areas.
- [x] Add README first-live summary, safeguards/try-it instructions, backups/undo/reporting guidance, and `live tested: partial` badge; correct stale dry-run and package-flow text.
- [x] Document installer privilege, touched paths, network/source behavior, consent, pins/checksum scope, non-actions and unaudited limits in `SECURITY.md` and `docs/SECURITY-MODEL.md`.
- [x] Add regression tests for prohibited absolute-assurance phrases and verification date/version/status consistency.
- [x] Run repository gates, review diff, commit changes and push branch; confirm PR is mergeable.

PR: https://github.com/nawab-safari/iarch-by-safari/pull/23
The GitHub static-checks workflow passed on head `dd72ff161be059451b2886313c2992985b3384c3` (run `52946923562`).

## Validation recorded for commit `dc59056`

- Full Python suite: 3,755 tests, 149 skipped, no failures.
- Shell suites: session installer, managed files, package audit, package state, shared library, and uninstall/rollback passed.
- ShellCheck and `bash -n` on tracked shell scripts and the two extensionless session launchers passed.
- Repository static/generated-file checks, Installer 3 audit, translation/TOML checks, data/keybinding/legacy-payload/submodule checks, forbidden-phrase/date/version tests, and `git diff --check` passed.

All of these are repository checks. They do not add live-machine evidence.

## Evidence boundaries

The report is based on existing supplied `report.txt` and `verified.md` artifacts and previously recorded test results. The evidence note says 2026-12-30, while the report filename was requested with 2026-12-31; no new target-machine run occurred here. Documentation does not treat parser checks, fake-package tests, or CI as validation of a real boot, compositor, transaction, or visual experience.
