# Installer command reference

Generated from `./install.sh --help` (the executable usage text is authoritative). Regenerate after changing CLI flags:

```sh
./install.sh --help > docs/INSTALLER-FLAGS.txt
```

```text
Usage: ./install.sh [--session classic|dynamic|legacy|all] [--themes all|none|LIST]
                  [--engine classic|dynamic] [--preset recommended|minimal|custom]
                  [--dry-run] [--resume] [--repair] [--update] [--uninstall] [--doctor]
                  [--yes] [--plain] [--answers FILE] [--allow-derivative] [--yay]
                  [--preflight-only] [--help]

  --session MODE    Select classic, dynamic, legacy v4, or all session payloads.
  --themes SELECT   Select all, none, or a comma-separated pack/preset ID list.
  --engine ENGINE   Record the intended login engine: classic or dynamic.
  --preset NAME     Choose recommended, minimal, or custom package scope.
  --dry-run         Run read-only checks and print the proposed scope; change nothing.
  --resume          Re-run the last saved plan; completed safe steps are idempotent.
  --repair          Re-run the install transaction to repair missing managed files.
  --update          Re-run the managed install using the current repository checkout.
  --uninstall       Run the existing conservative config/manifest rollback path.
  --doctor          Read-only system report; does not ask for sudo or make changes.
  --yes             Take the default each prompt advertises and ask nothing.
  --plain           Ask the text questionnaire instead of opening the wizard.
  --answers FILE    Read every answer from FILE (or - for stdin).
  --allow-derivative  Confirm support for a known Arch-based derivative.
  --yay             Use yay for the repository path; AUR confirmation remains interactive.
  --preflight-only  Print the read-only hardware and environment report.
  --help            This text.
```

`--dry-run` and `--doctor` are read-only. Mutating operations require a terminal and a non-root invoking user where applicable, use targeted sudo for privileged work, and keep their backups and manifest under the invoking user's state/config directories.
