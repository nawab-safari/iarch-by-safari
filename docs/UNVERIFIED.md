# Unverified work

## Installer unification — TODO(verify)

Installer changes remain in progress. Focused suites pass after fixes (`tests.test_installer_plan`, `tests.test_installer_wizard`, `tests.test_installer_modes`, and `tests.test_install_ui`; 112 tests, one skipped). Syntax checks and `git diff --check` pass.

The full repository suite was run using an isolated venv with `jsonschema` installed: 3,792 tests, 145 failures, 10 errors, 245 skipped. Failures include old assertions tied to the former full Fedora/legacy installer bodies, curses wizard screens, unrelated packaging/source line anchors, and pre-existing app documentation checks. They must be triaged rather than declared passing; the shims are an intentional migration, but their replacement tests must verify delegated behavior. No live VM tests have been performed.

Remaining validation: inspect failures and distinguish regressions from migration-contract tests; correct implementation and update only genuinely obsolete assertions with rationale; rerun the full suite; run fault-injection coverage; inspect final diff; perform disposable real Arch, BlackArch, and Fedora VM tests. Do not deploy in the meantime.
