# Installer unification progress

Status: **IN PROGRESS — NOT RELEASE READY**. Items are only checked after their complete acceptance criteria are built, tested, and committed. Current active branch: `arena/1763d30f-iarch-by-safari`.

- [ ] Make `install.sh` the sole supported user entry point, with old launchers as tested migration shims. Shims delegate and the new shim/builder smoke tests pass; full suite still has old-body contract failures requiring careful migration-test updates.
- [ ] Unify guided wizard, saved plans, themes, Classic/Dynamic/legacy sessions, and validated CLI overrides. Focused plan/wizard coverage passes; fault and live coverage incomplete.
- [ ] Implement distro dispatch for Arch, BlackArch, and Fedora with clear refusal for unsupported platforms. Dispatcher exists; Fedora legacy suite currently flags removed implementation details, and live validation is outstanding.
- [ ] Implement doctor, dry-run, resume, repair, update, and conservative uninstall operations. CLI smoke coverage exists; operational edge cases and uninstall tests remain incomplete.
- [ ] Ensure preflight is read-only, actionable, and safe around package-manager locks, keyrings, and mirrors. Unit/focused checks pass; fake lock-wait/fault matrix incomplete.
- [ ] Use transactional changes, backups, managed blocks, manifests, and rollback; retain normal-user execution with targeted sudo. Existing shared helpers remain; end-to-end transaction and fault coverage incomplete.
- [ ] Make optional-package failures explicit and nonfatal only where safe; keep AUR confirmation interactive (no `--noconfirm`). Shared AUR flags were corrected; comprehensive tests incomplete.
- [x] Build a tested single-file installer with integrity metadata. Builder smoke test passes; status propagation was fixed and retested. Covered by commit `4154ddc` and the `tests.test_installer_modes` builder smoke test.
- [ ] Add fault-injection and mode/CLI tests; pass all focused and full test suites. Focused tests pass (112, one skipped). Full suite currently fails (3,792 run; 145 failures, 10 errors, 245 skipped); triage required.
- [ ] Update user documentation and migration guidance. Installer flags page added; complete migration documentation remains.
- [ ] Complete disposable live VM validation on Arch, BlackArch, and Fedora; record outcomes.
- [ ] Review final diff, commit on the current branch, and report Done / Partial / UNTESTED-LIVE truthfully.

## Exact live test steps (still required)

For each disposable VM, snapshot first, clone the checkout, run `./install.sh --doctor`, then `./install.sh --dry-run --session classic --themes none`; verify no package/config/service mutation. Run the full guided install as a normal user with sudo available; inspect the manifest and backups; reboot and verify login/session; run `./install.sh --repair` and `./install.sh --update`; inject a controlled failure in a disposable copy and confirm rollback; finally run `./install.sh --uninstall` and verify unrelated user files remain untouched.

- **Arch Linux:** default pacman path; exercise optional AUR package selection and confirm the prompt explicitly.
- **BlackArch:** configured repositories; exercise `--yay` and verify AUR confirmations are not suppressed.
- **Fedora:** verify DNF/RPM preflight and rollback through the Fedora dispatcher; ensure Arch-only options refuse safely.

These are instructions only. No live VM test has run. Full-suite failures and verification notes are in `docs/UNVERIFIED.md`.
