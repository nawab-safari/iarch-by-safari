# `iarch_settings.look`

Purpose: strict parsing helpers for the shared look and safe managed-file operations.
Inputs: decoded records and literal templates; filesystem calls receive an explicit home and backup directory. Outputs: rendered text and atomic writes. This package never executes templates, invokes a shell, or installs applications.

`core.py` currently provides record validation, constrained variable substitution, path confinement, marker merging and atomic backup writes. The transactional multi-app orchestration and app manifests remain open; do not treat a helper as an end-to-end apply command.
