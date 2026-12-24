# Installer unification — final report

**Overall: Partial / not release-ready.** Work is on `arena/1763d30f-iarch-by-safari`. PR: https://github.com/nawab-safari/iarch-by-safari/pull/18. Commits: `6c94c08` (focused wizard/preflight fixes) and `4154ddc` (unified launchers, bundle smoke tests, docs). The branch was pushed and PR #18 opened.

## Task status

| Requirement | Status | Evidence / remaining work |
|---|---|---|
| One user entry point, compatibility/migration launchers | Partial | Launchers delegate to `install.sh`; dedicated shim tests pass. Full old-contract test suite has not been migrated/revalidated. |
| Wizard, plans, themes, Classic/Dynamic/legacy modes and explicit CLI overlays | Partial | Plan and wizard focused tests pass; integration/fault matrix and all session paths need fuller verification. |
| Arch/BlackArch/Fedora dispatch | Partial | Dispatcher and Fedora mode implementation exist. Full suite still contains failing assertions that inspect former launcher bodies; distro VM validation not done. |
| Doctor, dry-run, resume, repair, update, uninstall | Partial | CLI smoke tests cover read-only doctor/dry-run, help, and bad values. Mutation, resume, rollback and uninstall scenarios need more fake-based tests. |
| Read-only/actionable preflight and safe package-lock handling | Partial | Preflight/wizard tests pass; broad simulated lock/keyring/mirror matrix and live checks remain. |
| Targeted sudo, backups, managed writes, manifests and rollback | Partial | Existing shared helpers remain in use; complete failure-injection coverage was not finished. |
| Optional-package behavior and interactive AUR confirmation | Partial | `--noconfirm` removed from the changed yay calls. Full test coverage and live AUR prompt confirmation remain. |
| Standalone single-file bundle and integrity metadata | Done (smoke-tested) | `tools/build_single_installer.sh`; `tests.test_installer_modes` verifies executable help parity and SHA-256. Not an endorsement of live install behavior. |
| Fault-injection matrix and complete focused/full suite | Partial | Focused plan/wizard/mode/UI tests pass: 112 run, 1 skipped. Full suite: 3,792 run, 145 failures, 10 errors, 245 skipped (run with a temporary venv and `jsonschema`). The failure inventory/triage note is in `docs/UNVERIFIED.md`; no broad claim of passing tests is made. |
| User docs and generated CLI flags page | Partial | `docs/INSTALLER-FLAGS.md`, progress checklist, and unverified notes added; migration docs and generated-page consistency automation remain. |
| Real Arch, BlackArch, Fedora VM validation | UNTESTED-LIVE | No live VMs available/tested in this work. Exact steps below. |
| Final release readiness | Partial | Current branch pushed and PR opened; full-suite regressions and live testing block release. |

## Validation performed

- `PYTHONPATH=.:iarch/settings-app /tmp/iarch-test-venv/bin/python -m unittest -v tests.test_installer_plan tests.test_installer_wizard tests.test_installer_modes tests.test_install_ui`: **112 tests passed, 1 skipped**.
- `tests.test_installer_modes` and `tests.test_install_ui` after the bundle status-propagation and wizard summary changes: **39 passed**.
- Full command: `PYTHONPATH=.:iarch/settings-app /tmp/iarch-test-venv/bin/python -m unittest discover -s tests -v`: **3,792 run; 145 failures, 10 errors, 245 skipped**. See `docs/UNVERIFIED.md`; do not treat this as passing.
- `bash -n` on installer/shim/build scripts; `py_compile` for installer UI, preflight, and plan overlay; `git diff --check`: passed at the recorded check.
- No commit was made to claim that the full test suite passes. Commits above capture the current partial implementation and focused fixes.

## Exact live VM steps still required

Run separately on fresh disposable VMs, snapshot before each install, log the distro/version, command output and snapshot identifiers. Never use a personal workstation for fault injection.

1. Clone this branch and run `./install.sh --doctor`; save the JSON output. Run `./install.sh --dry-run --session classic --themes none`; verify packages, files, services, and display-manager selection are unchanged.
2. As a normal user with sudo configured, run the interactive guided install. Verify the chosen plan, confirmation boundaries, installed packages, backup files, manifest, enabled services, and login entry. Reboot and verify the intended session can start.
3. Run `./install.sh --repair` and `./install.sh --update`; verify idempotency and that user-owned configuration is preserved/backed up.
4. In a disposable VM snapshot and disposable checkout copy, inject a controlled failure after a managed file write and during a package step. Verify transaction recovery, backups, checkpoint/report accuracy, and that unrelated files remain untouched.
5. Run `./install.sh --uninstall`; verify only manifest-owned or installer-managed files are removed/restored and unrelated user files remain intact. Restore the VM snapshot afterward.

### Arch Linux

Use the default pacman path, then separately select an AUR optional package and verify yay prompts for explicit confirmation (never suppressed). Test active and stale-lock preflight cases without deleting a lock automatically.

### BlackArch

Use a supported BlackArch image with its configured repositories. Run the ordinary pacman route and the explicit `--yay` route; verify repository and AUR confirmation behavior, package-manager lock refusal/wait policy, and recovery after a canceled transaction.

### Fedora

Run through `fedora_install.sh`'s migration/delegation path and `install.sh --distro fedora`. Verify DNF preflight, package installation and rollback, session files and service handling. Confirm Arch-only package/AUR actions refuse safely rather than invoking pacman/yay.

These steps are not claimed as completed. Revisit this report and the progress checklist after full-suite triage and actual VM validation.
